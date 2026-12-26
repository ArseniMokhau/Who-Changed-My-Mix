import { BullModule } from '@nestjs/bull';
import { Module } from '@nestjs/common';
import { TypeOrmModule } from '@nestjs/typeorm';
import { StorageModule } from '../storage/storage.module';
import { VersionsModule } from '../versions/versions.module';
import { Comparison } from './comparison.entity';
import { ComparisonsController } from './comparisons.controller';
import { COMPARISON_QUEUE, ComparisonsService } from './comparisons.service';
import {
  LANGUAGE_MODEL_CONFIG,
  loadLanguageModelConfig,
} from './language-model.config';
import { LanguageModelService } from './language-model.service';

@Module({
  imports: [
    TypeOrmModule.forFeature([Comparison]),
    BullModule.registerQueue({ name: COMPARISON_QUEUE }),
    StorageModule,
    VersionsModule,
  ],
  controllers: [ComparisonsController],
  providers: [
    {
      provide: LANGUAGE_MODEL_CONFIG,
      useFactory: () => loadLanguageModelConfig(),
    },
    LanguageModelService,
    ComparisonsService,
  ],
})
export class ComparisonsModule {}
