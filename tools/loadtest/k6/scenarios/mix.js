// Gemischte Last (#126): Grundlast, Dauerlauf, Spitze und Kurzlauf mit demselben Lastprofil. Aufruf über
// bin/gymprint-loadtest run <grundlast|dauerlauf|spitze|kurzlauf>; Profil über PROFILE oder USERS/DURATION.
import { account, CLIENT_THRESHOLDS } from '../lib.js';
import { browse, chat, gymCare, rivals, training } from '../roles.js';

const PROFILES = {
  grundlast: { users: 100, duration: '30m' },
  dauerlauf: { users: 100, duration: '4h' },
  spitze: { users: 200, duration: '10m' },
  kurzlauf: { users: 20, duration: '5m' },
};
const profile = PROFILES[__ENV.PROFILE] || PROFILES.grundlast;
const users = Number(__ENV.USERS || profile.users);
const duration = __ENV.DURATION || profile.duration;

export const options = {
  scenarios: {
    mix: {
      executor: 'constant-vus',
      vus: users,
      duration,
      gracefulStop: '30s',
    },
  },
  // Spitze nur zur Information: keine Schwellen
  thresholds: __ENV.PROFILE === 'spitze' ? {} : CLIENT_THRESHOLDS,
  summaryTrendStats: ['avg', 'med', 'p(90)', 'p(95)', 'p(99)', 'max'],
};

/** Rolle aus der Nummer der VU: 12 von 20 trainieren, 4 lesen, 2 chatten, je 1 pflegt Gyms bzw. Kontrahenten. */
export function role(vu) {
  const slot = (vu - 1) % 20;
  if (slot < 12) return training;
  if (slot < 16) return browse;
  if (slot < 18) return chat;
  if (slot < 19) return gymCare;
  return rivals;
}

export default function () {
  const entry = account();
  role(__VU)(entry);
}
