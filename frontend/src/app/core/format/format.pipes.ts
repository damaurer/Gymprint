import { Pipe, PipeTransform, inject } from '@angular/core';

import { FormatService } from './format.service';
import { WeightUnit } from './weight';

// Die Pipes sind nicht „pure“, damit Sprache und Einheit sofort wirken. Der Aufwand bleibt klein,
// weil FormatService die Intl-Formate je Sprache nur einmal anlegt.

/** {{ 82.5 | gpWeight }} → „82,5 kg“ bzw. „181,9 lb“ */
@Pipe({ name: 'gpWeight', pure: false })
export class WeightPipe implements PipeTransform {
  private readonly format = inject(FormatService);
  transform(kg: number | null | undefined, unit?: WeightUnit): string {
    return kg == null ? '' : this.format.weight(kg, unit);
  }
}

/** {{ 3930 | gpDuration }} → „1:05:30“ */
@Pipe({ name: 'gpDuration', pure: false })
export class DurationPipe implements PipeTransform {
  private readonly format = inject(FormatService);
  transform(seconds: number | null | undefined): string {
    return seconds == null ? '' : this.format.duration(seconds);
  }
}

/** {{ 5200 | gpDistance }} → „5,2 km“ */
@Pipe({ name: 'gpDistance', pure: false })
export class DistancePipe implements PipeTransform {
  private readonly format = inject(FormatService);
  transform(meters: number | null | undefined): string {
    return meters == null ? '' : this.format.distance(meters);
  }
}

/** {{ 18640 | gpNumber }} → „18.640“ */
@Pipe({ name: 'gpNumber', pure: false })
export class NumberPipe implements PipeTransform {
  private readonly format = inject(FormatService);
  transform(value: number | null | undefined, digits = 0): string {
    return value == null ? '' : this.format.number(value, digits);
  }
}

/** {{ startedAt | gpRelative }} → „vor 12 Min.“ */
@Pipe({ name: 'gpRelative', pure: false })
export class RelativeTimePipe implements PipeTransform {
  private readonly format = inject(FormatService);
  transform(value: Date | string | number | null | undefined): string {
    return value == null ? '' : this.format.relative(value);
  }
}

/** {{ day | gpDate: 'long' }} → „Donnerstag, 12. November“ */
@Pipe({ name: 'gpDate', pure: false })
export class DatePipe implements PipeTransform {
  private readonly format = inject(FormatService);
  transform(
    value: Date | string | number | null | undefined,
    style: 'short' | 'long' | 'weekday' | 'time' = 'short',
  ): string {
    return value == null ? '' : this.format.date(value, style);
  }
}

export const FORMAT_PIPES = [
  WeightPipe,
  DurationPipe,
  DistancePipe,
  NumberPipe,
  RelativeTimePipe,
  DatePipe,
] as const;
