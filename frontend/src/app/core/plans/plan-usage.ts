import type { LocalExportSection } from '../data/user-data-export';
import type { LocalExerciseUsage } from '../exercises/own-exercise';
import { PLAN_ENTITY, toPlan } from './plan';
import { estimatePlanDuration } from './plan-duration';

/** Löschschutz im Client (FA-EXER-06): Pläne, die die Übung enthalten, wie `PlanExerciseUsage` auf dem Server. */
export const planExerciseUsage: LocalExerciseUsage = {
  async uses(db, exerciseId) {
    const names = (await db.records(PLAN_ENTITY).toArray())
      .map(toPlan)
      .filter((plan) => plan.exercises.some((exercise) => exercise.exerciseId === exerciseId))
      .map((plan) => plan.name)
      .sort((a, b) => a.localeCompare(b));
    return names.length === 0 ? [] : [{ area: 'plans', names: [...new Set(names)] }];
  },
};

/** Pläne im Export ohne Server (#52): Felder und Reihenfolge wie `PlanDataContributor.PlanRecord`, nach ID sortiert. */
export const planExportSection: LocalExportSection = {
  section: 'plans',
  async build(db): Promise<Record<string, unknown[]>> {
    const plans = (await db.records(PLAN_ENTITY).toArray()).map(toPlan);
    if (plans.length === 0) return {};
    return {
      plan: plans.map((plan) => ({
        id: plan.id,
        name: plan.name,
        description: plan.description ?? null,
        tags: plan.tags,
        origin: plan.origin,
        archived: plan.archived,
        estimatedDurationSeconds: estimatePlanDuration(plan.exercises),
        exercises: plan.exercises,
      })),
    };
  },
};
