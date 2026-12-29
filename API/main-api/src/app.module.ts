import { Module } from '@nestjs/common';
import { TypeOrmModule } from '@nestjs/typeorm';
import { BullModule } from '@nestjs/bull';
import { AudioModule } from './audio/audio.module';
import { ComparisonsModule } from './comparisons/comparisons.module';
import { SongsModule } from './songs/songs.module';
import { VersionsModule } from './versions/versions.module';
import { WorkerModule } from './worker/worker.module';
import { loadConnectionSettings } from './config/connections';

const connections = loadConnectionSettings();

@Module({
  imports: [
    // PostgreSQL
    TypeOrmModule.forRoot({
      type: 'postgres',
      ...connections.database,
      autoLoadEntities: true,
      synchronize: true, // Only in development
    }),
    // Redis
    BullModule.forRoot({
      redis: connections.redis,
    }),
    AudioModule,
    SongsModule,
    VersionsModule,
    ComparisonsModule,
    WorkerModule,
  ],
})
export class AppModule {}
