import { bootstrapApplication } from '@angular/platform-browser';
import { appConfig } from './app/app.config';
import { App } from './app/app';
import { routes } from './app/app.routes';
import { warmUpRoute } from './app/core/performance/route-warmup';

// Bausteine der aufgerufenen Seite parallel zum Start und zu den Guards laden (#258)
void warmUpRoute(routes, location.pathname);
bootstrapApplication(App, appConfig).catch((err) => console.error(err));
