import { ModelSignal, signal } from '@angular/core';
import { ControlValueAccessor } from '@angular/forms';

/**
 * Gemeinsame Anbindung eigener Formularelemente an Angular Forms (ControlValueAccessor).
 * Das Element selbst hält den Wert als model(), damit es auch ohne Forms nutzbar ist.
 */
export abstract class ModelValueAccessor<T> implements ControlValueAccessor {
  abstract readonly value: ModelSignal<T>;
  readonly formDisabled = signal(false);
  private onChange: (value: T) => void = () => undefined;
  protected onTouched: () => void = () => undefined;

  writeValue(value: T): void {
    this.value.set(value ?? this.emptyValue());
  }

  registerOnChange(fn: (value: T) => void): void {
    this.onChange = fn;
  }

  registerOnTouched(fn: () => void): void {
    this.onTouched = fn;
  }

  setDisabledState(disabled: boolean): void {
    this.formDisabled.set(disabled);
  }

  /** Neuer Wert durch die Bedienung: setzt das Modell und meldet ihn an Forms. */
  protected update(value: T): void {
    this.value.set(value);
    this.onChange(value);
  }

  protected abstract emptyValue(): T;
}
