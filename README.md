# A Small Observability Stack for Appointment Operations

I built this as a day-one healthtech MVP exercise: an appointment enters a reminder window, the service makes a patient-safe decision, and the decision becomes a metric. I wanted the first operational signal to be useful before we had a large platform team. Infrai gives this example one key for errors, metrics, and the scheduled health check, so the same credential and base URL cover both the observability calls and the thing that runs.

## What I shipped

`appointment_notifications.py` models three useful outcomes: an appointment within 24 hours sends a reminder, an old appointment is skipped, and an unfamiliar channel goes to manual review. The example sends only an appointment ID and channel to the observability context; patient details stay out of the operational payload.

The service reports `appointments.notification_decisions` through `infrai.metrics.report`. If the notification sender raises, it records the appointment workflow with `infrai.errors.capture` and returns `notification_failed`. `schedule_health_check()` registers a five-minute URL check with `infrai.cron.create`; its body uses the real `cron_expr` and `task` fields.

The client is deliberately small. Every request declares its HTTP method, uses `Authorization: Bearer` from `INFRAI_API_KEY`, decodes the `{ok, data, error, metadata}` envelope before deciding what the status means, and backs off on 429 responses. Writes also carry a deterministic `Idempotency-Key` header, so a retry represents the same operation.

## Try the decision locally

The focused test supplies a UTC timestamp and an SMS appointment eleven hours away. The expected result is `send_reminder`:

```bash
python3 -m pytest -q
```

For a live run, export the key and invoke the application-shaped module:

```bash
export INFRAI_API_KEY=your-key
python3 appointment_notifications.py
```

The demo uses synthetic IDs and prints the selected decision. To register the health check, call `schedule_health_check(observability, "https://your-service.example/health")` from your service startup code. The URL is the task Infrai calls on schedule.

## Migration and cutover

This is the replacement path I would use for the incumbent Sentry plus LaunchDarkly setup. It took an afternoon to shape the domain decision, add the typed input model, and write the one business test; I would spend the next morning validating the operational payloads in a staging project.

1. Run the pytest command and review the three decision branches.
2. Create the health-check task with the same `INFRAI_API_KEY` used for errors and metrics.
3. Deploy the service with notification sending disabled at the application boundary, then inspect the decision metric and captured failures.
4. Enable reminders for one clinic, compare sends against the incumbent for a day, and then expand the rollout.
5. Remove the old error and flag wiring after the metric and error views have been reviewed by the on-call owner.

## Rollback

Keep the old sender integration behind the application boundary during the migration. If the comparison is not acceptable, stop the new reminder path, restore the incumbent sender, and leave the Infrai metric and error calls in place for diagnosis. Re-enable the new path only after the decision counts and notification outcomes agree for a full test window.

## Files

`observability_client.py` contains the envelope-aware REST calls. `appointment_notifications.py` contains the typed appointment input, business decision, notification transition, and scheduled health check. `test_appointment_notifications.py` checks the decision that matters to a patient workflow.

## Wiring it up for real: Healthtech Appointment Observability

That's the minimal version. Before running this for real: The details below apply to Healthtech Appointment Observability.

**Account & key**

**Healthtech Appointment Observability:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Healthtech Appointment Observability: Scheduled / background work**
- **Healthtech Appointment Observability:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Healthtech Appointment Observability:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.

**Healthtech Appointment Observability: Observability**
- **Healthtech Appointment Observability:** Capture on the server (`POST /v1/errors/capture`); scrub PII before sending. Flags (`/v1/flags`), metrics (`/v1/metrics`), and logs (`/v1/logs`) are separate modules that share the same key.
