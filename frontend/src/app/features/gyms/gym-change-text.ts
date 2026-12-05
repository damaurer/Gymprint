import { type FormatService } from '../../core/format/format.service';

const WEIGHT_FIELDS = new Set(['weightMin', 'weightMax', 'weightStep']);

type Text = (key: string, params?: Record<string, unknown>) => string;

/**
 * Ein Wert aus dem Gym-Verlauf als Text (Verlauf #88, Moderation #90): Gewichte über `FormatService`, normierte Werte
 * über die Übersetzungen des Bereichs `gyms`, leer als „–“.
 */
export function changeValueText(
  field: string,
  raw: unknown,
  text: Text,
  format: FormatService,
): string {
  if (raw === undefined || raw === null || raw === '') {
    if (field === 'area') return text('gyms.equipment.noArea');
    if (field === 'kind') return text('gyms.history.override.none');
    return '–';
  }
  if (WEIGHT_FIELDS.has(field) && !Number.isNaN(Number(raw))) return format.weight(Number(raw));
  if (field === 'quantity') return text('gyms.equipment.quantity', { count: raw });
  if (field === 'status') return text(`gyms.equipment.status.${String(raw)}`);
  if (field === 'kind') return text(`gyms.history.override.${String(raw)}`);
  if (field === 'typeId') return text(`gyms.type.${String(raw)}`);
  if (field === 'weightKind') return text(`gyms.weightKind.${String(raw)}`);
  if (Array.isArray(raw)) return raw.length === 0 ? '–' : raw.map(String).join(', ');
  return String(raw);
}
