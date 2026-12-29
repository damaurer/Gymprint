# Privacy notice for Gymprint

Version 1 (draft #129, as of 3 December 2026). Applies from activation in the administration. The German version is
authoritative.

Gymprint is a training app for a closed group of invited members. This notice explains which data Gymprint processes,
why, for how long, and what rights you have. Some features need separate consent: health data in your fitness profile and
the rivals mode. You can withdraw either at any time.

## 1 Controller and contact

[Name of the operator]
[Postal address]
Email: [privacy contact address]

There is [no data protection officer because none is required / name and contact].

## 2 Where your data is stored

Gymprint runs on a server in a data centre in Germany, under a data processing agreement. Database, backups, logs and
metrics are stored there; the second backup location is also in Germany. Gymprint uses no map or address service; you
enter gym addresses yourself.

On your device, Gymprint stores your training data so the app also works offline (browser storage, separate per person).
When you sign out you can have it deleted.

## 3 What Gymprint processes and why

| Area | Data | Purpose | Legal basis |
|---|---|---|---|
| Account and sign-in | Name, email address, credentials and second factor (in the sign-in service Keycloak), session | Access to the app, invitation, password reset | Contract (Art. 6(1)(b) GDPR) |
| Training | Plans, programme, workouts with sets, personal records, exercise and machine settings, own exercises | Planning and logging training, statistics | Contract |
| Fitness profile | Goals, experience, training days, preferences, notes; gender only for the grammatical form of personal texts | Suitable plans and proposals | Contract |
| Health data | Body data (e.g. weight, measurements) and limitations | Taking them into account in plans and proposals, history of your body data | Explicit consent (Art. 9(2)(a) GDPR), see 5 |
| Nutrition | Meals, calories, macronutrients, water, goals | Food diary, statistics | Contract |
| Gyms and equipment | Gyms, machines, weight ranges, reports, confirmations; your home gym; share links | Shared gym database, which exercises are possible where | Contract; for contributions visible to everyone also legitimate interest in a reliable database (Art. 6(1)(f) GDPR) |
| AI coach | Chat, onboarding conversation, plan proposals, voice commands as text | Advice, plans and proposals, commands during training | Contract; only while "Use AI coach" is on |
| Rivals mode | see 7 | Motivating each other | Consent (Art. 6(1)(a) GDPR) |
| Notifications | Push subscription of your device, reminder times, quiet hours | Reminders, coach answers, proposals, rivals | Consent through your browser's permission |
| Operation and security | Access logs with shortened IP addresses, error logs without content, metrics without personal reference | Operation, troubleshooting, protection against abuse | Legitimate interest (Art. 6(1)(f) GDPR) |
| Loading times | Speed measurements of the app (Web Vitals) per area and device class, aggregated anonymously | Keeping the app fast | Legitimate interest |

Gymprint uses no advertising, no analytics or tracking services and no third-party cookies. There is only a technically
necessary session cookie (up to 30 days, for sign-in only), a cookie that protects forms (CSRF) and three cookies that
let the server load the app faster (one year each, not linked to you as a person): the language and time zone of your
device and a marker whether the data on the device is already complete.

## 4 AI coach and anonymisation

The language model behind the AI coach is run by an external provider: currently [Anthropic PBC, San Francisco, USA] with the Claude model. Processing may take place outside the EU
[legal basis for the transfer to the USA, e.g. EU-US Data Privacy Framework or standard contractual clauses, and retention
at the provider to be checked before launch]. Before a request leaves the server, Gymprint removes everything that identifies you: name, email address and
identifiers are replaced by placeholders, data is coarsened (e.g. age group instead of date of birth, relative instead
of exact days). Health data goes to the model only with your consent and never linked to you. Anonymisation is tested
before any provider is enabled and monitored continuously.

**Residual risk:** What you type into the chat yourself goes to the model as text. Do not write names, addresses or other
details that identify you. Gymprint masks recognised contact details, addresses, phone numbers and names and makes dates
relative, but cannot reliably recognise every free text.

You can switch the AI coach off in the settings ("Use AI coach"); then no data goes to the provider. Chat content and
answers never appear in logs. Agent runs are deleted after 90 days; you delete the chat history yourself with "Clear
chat".

If you let Gymprint recognise a machine from a photo, only the photo goes to the provider: scaled down, re-encoded,
without location, capture time or camera data and without any details about you or your gym. The photo is not stored
and is discarded after the answer. Please photograph only the machine, not other people.

The same applies to photos of food. Our server then looks up the nutrition values at USDA FoodData Central (USA) and Open
Food Facts (France); only the name of the food goes there, not the photo and nothing about you.

If the coach searches the web for an exercise, only the exercise name goes to a search engine [search provider], never
data about you.

If the provider changes, there will be a new version of this notice for you to accept again.

## 5 Health data

Gymprint stores body data and limitations only with your explicit consent, which you give online in your fitness profile.
Without consent these fields stay locked, and the onboarding conversation redacts such passages before the model sees
them. You can withdraw consent at any time, even offline: either deleting the data or only for future processing. In
stored earlier plan proposals they are redacted when you withdraw. Nobody but you sees health data, not even the
administration, and it never goes to rivals.

## 6 Location, microphone and camera

- **Location:** Only if you allow it, Gymprint determines your current gym once or searches for nearby gyms. Coordinates
  are rounded to about 100 m, used only for that request and neither stored nor logged. If you add a gym and tap “Use my
  location”, your location (rounded to about 10 m) is stored as the gym’s position so others can find it nearby. Others
  only see the gym’s position, not who added it.
- **Microphone:** Speech recognition runs entirely on your device (a speech package you download once). Audio is never
  stored and never sent to the server. Only the recognised text of a command may go to the AI coach if the coach is on;
  dictated text only goes into the input field.
- **Camera:** only for scanning a QR code in the rivals mode; the image does not leave your device.

## 7 Rivals mode

The mode is voluntary and needs its own consent (independent of the consent for health data).

- **What is shared:** your display name, whether the mode is on or paused, that you started a workout (with the name of
  the training day and the number of exercises), new personal records with exercise and value (the value only if you
  share it) and your reactions. **Not** shared: email address, gym, location, body data, nutrition, plans, duration and
  end of a workout.
- **With whom:** only people you connected with in person (QR code or number code) and who confirmed. The administration
  sees no names and no histories, only reports with a number. The AI coach receives no data from the mode.
- **Gender:** the value from your fitness profile only sets the grammatical form of the reaction texts you receive; it is
  never passed on as a value.
- **Retention:** events, reactions and deliveries are deleted after 90 days, delivery logs after 7 days, pairing codes
  hourly after expiry (valid for 15 seconds, or 60 seconds for the number code).
- **Withdrawal:** at any time under Settings → "Rivals". It ends all connections and deletes your events and reactions,
  also on your rivals' side; your blocks remain. Switching off or pausing deletes nothing.
- **Reports:** if you report someone, the administration sees the reason and your note, not your name. Reports are kept
  for handling; after an account deletion without the deleted person.

## 8 Notifications

You only get push notifications if you allow them in your browser. They travel encrypted through the push service of
your browser vendor (e.g. Google, Apple, Mozilla, Microsoft); data may be transferred to countries outside the EU. The
service only sees encrypted data and the address of your device. Notifications are readable on the lock screen; with
"Hide details" they show no content. Signing out removes your device's subscription.

## 9 Shared data: gyms and proposed exercises

Gyms, machines, reports and confirmations are visible to all members, but never with your name. Internally Gymprint
stores who made a change, to counter abuse. Exercises you propose for everyone become part of the library. When you
delete your account, these contributions remain without any link to you. Your home gym is visible only to you and the
people you share it with; it is deleted with your account.

## 10 How long data is kept

| Data | Period |
|---|---|
| Account and training data | until you delete your account |
| AI coach agent runs, daily usage | 90 days |
| Chat history | until you clear it or delete your account |
| Rivals mode events, reactions and deliveries | 90 days, delivery logs 7 days |
| Reminder delivery records | 30 days |
| Synchronisation change log | 90 days |
| Logs (shortened IP addresses, no content) | 14 days |
| Metrics without personal reference | 62 days |
| Backups | 30 days |

When you delete your account, Gymprint deletes your data immediately, including your account in the sign-in service. It
disappears from backups after 30 days at the latest; if a backup is restored, Gymprint deletes deleted accounts again.

## 11 Recipients

- Hosting provider of the server in Germany [name] (processor)
- Payment service Stripe [Stripe Payments Europe, Ltd., Ireland] for passing on AI costs, only if you add a payment method: email address, customer number and daily amounts; you enter card or account details directly at Stripe, Gymprint never sees them. For payments Stripe is [an independent controller or processor, to be checked]; legal basis is the cost pass-through agreement (Art. 6(1)(b) GDPR), billing records are kept for 25 months, or as required by law at Stripe.
- Search engine for exercise names [provider], without data about you
- Push services of browser vendors (see 8)
- Email delivery for invitations and passwords [mail server provider] (processor)
- Rivals only as described in 7

The Gymprint administration does not see content such as workouts, nutrition, health data or chats.

## 12 Your rights

You have the right of access (Art. 15 GDPR), rectification (Art. 16), erasure (Art. 17), restriction (Art. 18), data
portability (Art. 20) and to object to processing based on legitimate interest (Art. 21). You can withdraw consent at any
time with effect for the future (Art. 7(3)).

Much of this you do yourself in the settings: "Export data" gives you all your data as a file, "Delete account" deletes
it. For anything else write to [contact address].

You can lodge a complaint with a data protection supervisory authority, e.g. [authority responsible for the operator].

## 13 Changes

If providers, retention periods or the kinds of data change, there will be a new version of this notice. Gymprint shows
it the next time you open the app, and you accept it again.
