from fastapi import FastAPI
from contextlib import asynccontextmanager
import redis
import json
import asyncio
from functools import partial
from ai_engine import analyze_audio
import requests
from webhook import build_webhook_payload
from settings import load_settings
from comparison_job import run_comparison_job
from heartbeat import start_heartbeat


settings = load_settings()
redis_client = redis.Redis(host=settings.redis_host, port=settings.redis_port, db=0, decode_responses=True)

QUEUE_NAME = 'bull:audio-analysis:wait'
COMPARISON_QUEUE = 'bull:comparison:wait'
SEND_TIMEOUT_SEC = 30


def send_comparison(comparison_id: str, part: str, payload: dict) -> None:
    response = requests.put(f"{settings.comparisons_url}/{comparison_id}/{part}", json=payload, timeout=SEND_TIMEOUT_SEC)
    print(f"Sent {part} of comparison {comparison_id} to the API. Status: {response.status_code}.")


async def compare(job_key: str, job_data: dict) -> None:
    comparison_id = job_data["comparisonId"]
    print(f"Picked up comparison {comparison_id} ({job_data['kind']}).")
    try:
        await asyncio.to_thread(run_comparison_job, job_data, settings.with_stems, partial(send_comparison, comparison_id))
    finally:
        redis_client.delete(job_key)


async def process_queue():
    while True:
        try:

            # one job at a time, so a comparison and an analysis never need the memory together; the oldest is taken first
            job = redis_client.brpop([QUEUE_NAME, COMPARISON_QUEUE], timeout=2)

            if job:
                queue_name, job_id = job

                job_key = f"{queue_name.removesuffix(':wait')}:{job_id}"
                raw_data = redis_client.hget(job_key, "data")

                if raw_data:

                    job_data = json.loads(raw_data)
                    if queue_name == COMPARISON_QUEUE:
                        await compare(job_key, job_data)
                        continue

                    file_path = job_data.get('filePath')
                    metadata_id = job_data.get('metadataId')

                    print(f"Picked up {metadata_id}.")
                    print(f"Analyzing file at: {file_path}.")

                    analysis_result = await asyncio.to_thread(analyze_audio, file_path)
                    print(f"Analysis results {metadata_id}: {analysis_result}.")

                    webhook_payload = build_webhook_payload(metadata_id, analysis_result)
                    try:
                        response = requests.post(settings.webhook_url, json=webhook_payload)
                        print(f"Webhook sent to API! Status: {response.status_code}.")
                    except Exception as e:
                        print(f"Failed to send webhook to API: {e}.")

                    redis_client.delete(job_key)
                    print(f"Deleted job data {job_key} from Redis to free memory.")
                    
                else:
                    print(f"Job {job_id} popped, but data payload was missing.")

        except Exception as ex:
            print(f"Error processing queue: {ex}.")

        await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(app: FastAPI):

    start_heartbeat(redis_client, settings.weights)
    asyncio.create_task(process_queue())

    yield


app = FastAPI(lifespan=lifespan)