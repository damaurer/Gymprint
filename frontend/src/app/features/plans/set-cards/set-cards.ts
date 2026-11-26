import { ChangeDetectionStrategy, Component, computed } from '@angular/core';

import type { TrackingType } from '../../../core/plans/set-fields';
import { SET_CARD_STYLES, SetCard, SetValue, SetValueAdd } from './set-card';

/** Wiederholungen mit Gewicht, Körpergewicht oder Unterstützung (FA-CONF-02, FA-TYPE-09): Gewicht (bei Körpergewicht als optionales „Zusatzgewicht“), Wiederholungen, Pause. */
@Component({
  selector: 'gp-reps-set-card',
  imports: [SetValue, SetValueAdd],
  template: `
    @if (context().type === 'reps_bodyweight') {
      <gp-set-value
        [field]="'reps'"
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
      @if (has('weightKg')) {
        <gp-set-value
          [field]="'weightKg'"
          removable
          [set]="set()"
          [context]="context()"
          [row]="row()"
          (changed)="changed.emit($event)"
        />
      } @else {
        <gp-set-value-add
          [field]="'weightKg'"
          [set]="set()"
          [context]="context()"
          [row]="row()"
          (changed)="changed.emit($event)"
        />
      }
    } @else {
      @if (has('weightKg')) {
        <gp-set-value
          [field]="'weightKg'"
          removable
          [set]="set()"
          [context]="context()"
          [row]="row()"
          (changed)="changed.emit($event)"
        />
      } @else {
        <gp-set-value-add
          [field]="'weightKg'"
          [set]="set()"
          [context]="context()"
          [row]="row()"
          (changed)="changed.emit($event)"
        />
      }
      <gp-set-value
        [field]="'reps'"
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
    }
    @if (context().showRest) {
      <gp-set-value
        [field]="'restSeconds'"
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
    }
  `,
  styles: SET_CARD_STYLES,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RepsSetCard extends SetCard {}

/** Halten auf Zeit (FA-TYPE-06): Zielzeit, optional Zusatzgewicht, Pause. */
@Component({
  selector: 'gp-hold-set-card',
  imports: [SetValue, SetValueAdd],
  template: `
    <gp-set-value
      [field]="'durationSeconds'"
      [set]="set()"
      [context]="context()"
      [row]="row()"
      (changed)="changed.emit($event)"
    />
    @if (has('weightKg')) {
      <gp-set-value
        [field]="'weightKg'"
        removable
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
    } @else {
      <gp-set-value-add
        [field]="'weightKg'"
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
    }
    @if (context().showRest) {
      <gp-set-value
        [field]="'restSeconds'"
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
    }
  `,
  styles: SET_CARD_STYLES,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HoldSetCard extends SetCard {}

/** Intervall (FA-TYPE-04): Arbeitszeit, Pausenzeit und Runden als drei große Zahlen, optional Intensität der Arbeitsphase; Vorlagen und Intensität der Pausenphase stellt der Konfigurator für die ganze Übung ein. */
@Component({
  selector: 'gp-interval-set-card',
  imports: [SetValue, SetValueAdd],
  template: `
    <gp-set-value
      [field]="'durationSeconds'"
      [set]="set()"
      [context]="context()"
      [row]="row()"
      (changed)="changed.emit($event)"
    />
    <gp-set-value
      [field]="'restSeconds'"
      [set]="set()"
      [context]="context()"
      [row]="row()"
      (changed)="changed.emit($event)"
    />
    <gp-set-value
      [field]="'rounds'"
      [set]="set()"
      [context]="context()"
      [row]="row()"
      (changed)="changed.emit($event)"
    />
    @if (has('intensityValue')) {
      <gp-set-value
        [field]="'intensityValue'"
        removable
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
    } @else {
      <gp-set-value-add
        [field]="'intensityValue'"
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
    }
  `,
  styles: SET_CARD_STYLES,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class IntervalSetCard extends SetCard {}

/** Ausdauer (FA-TYPE-05): Dauer und/oder Distanz (Wahl im Konfigurator), optional Intensität. */
@Component({
  selector: 'gp-endurance-set-card',
  imports: [SetValue, SetValueAdd],
  template: `
    @if (has('durationSeconds')) {
      <gp-set-value
        [field]="'durationSeconds'"
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
    }
    @if (has('distanceMeters')) {
      <gp-set-value
        [field]="'distanceMeters'"
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
    }
    @if (has('intensityValue')) {
      <gp-set-value
        [field]="'intensityValue'"
        removable
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
    } @else {
      <gp-set-value-add
        [field]="'intensityValue'"
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
    }
  `,
  styles: SET_CARD_STYLES,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EnduranceSetCard extends SetCard {}

/** Gewicht und Strecke (FA-TYPE-08): Gewicht und Distanz oder Zeit (Wahl im Konfigurator), Pause. */
@Component({
  selector: 'gp-weight-distance-set-card',
  imports: [SetValue, SetValueAdd],
  template: `
    @if (has('weightKg')) {
      <gp-set-value
        [field]="'weightKg'"
        removable
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
    } @else {
      <gp-set-value-add
        [field]="'weightKg'"
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
    }
    @if (has('distanceMeters')) {
      <gp-set-value
        [field]="'distanceMeters'"
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
    }
    @if (has('durationSeconds')) {
      <gp-set-value
        [field]="'durationSeconds'"
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
    }
    @if (context().showRest) {
      <gp-set-value
        [field]="'restSeconds'"
        [set]="set()"
        [context]="context()"
        [row]="row()"
        (changed)="changed.emit($event)"
      />
    }
  `,
  styles: SET_CARD_STYLES,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class WeightDistanceSetCard extends SetCard {}

/**
 * Wählt die Satzkarte zur Erfassungsart; der Konfigurator (und später das Training, #68/#69) bindet nur diese Hülle.
 */
@Component({
  selector: 'gp-set-card',
  imports: [EnduranceSetCard, HoldSetCard, IntervalSetCard, RepsSetCard, WeightDistanceSetCard],
  template: `
    @switch (kind()) {
      @case ('reps') {
        <gp-reps-set-card
          [set]="set()"
          [context]="context()"
          [row]="row()"
          (changed)="changed.emit($event)"
        />
      }
      @case ('hold_time') {
        <gp-hold-set-card
          [set]="set()"
          [context]="context()"
          [row]="row()"
          (changed)="changed.emit($event)"
        />
      }
      @case ('interval') {
        <gp-interval-set-card
          [set]="set()"
          [context]="context()"
          [row]="row()"
          (changed)="changed.emit($event)"
        />
      }
      @case ('endurance') {
        <gp-endurance-set-card
          [set]="set()"
          [context]="context()"
          [row]="row()"
          (changed)="changed.emit($event)"
        />
      }
      @case ('weight_distance') {
        <gp-weight-distance-set-card
          [set]="set()"
          [context]="context()"
          [row]="row()"
          (changed)="changed.emit($event)"
        />
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SetCardHost extends SetCard {
  protected readonly kind = computed(() => SET_CARD_KIND[this.context().type]);
}

/** Satzkarte je Erfassungsart; die drei Wiederholungsarten teilen sich eine Karte. */
export const SET_CARD_KIND: Readonly<Record<TrackingType, string>> = {
  reps_weight: 'reps',
  reps_bodyweight: 'reps',
  reps_assisted: 'reps',
  hold_time: 'hold_time',
  interval: 'interval',
  endurance: 'endurance',
  weight_distance: 'weight_distance',
};
