set -e
cat > README.md <<'EOF'
# Tennis club site

One Node app with a Postgres database on a single small server. 180 members, about 3 events a week. One volunteer looks after it in the evenings.
EOF
cat > reminders.md <<'EOF'
# Design: event reminders

Members get a reminder the day before an event they signed up for.

## Parts

- `event-service` publishes `event.upcoming` to a Kafka cluster with 3 brokers.
- `reminder-service` reads the topic, looks up who signed up and publishes one `reminder.due` per member.
- `delivery-service` reads `reminder.due` and sends the message.
- Redis holds a lock per reminder so that nobody gets it twice.
- The three services and Redis run on a new Kubernetes cluster.

## Retry settings

- Delivery is tried 5 times, with 1, 2, 4, 8 and 16 seconds in between.
- After that the message goes to a dead-letter topic.

## Not decided

- SMS costs about 0.08 euros per message, e-mail is free. The board has asked for both at some point.
- Some members would like a reminder to sign up when they have not answered yet. Others called that spam last year.
EOF
