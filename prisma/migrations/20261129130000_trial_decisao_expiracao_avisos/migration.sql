CREATE TABLE "subscription_trial_reminders" (
  "subscription_id" CHAR(36) NOT NULL,
  "days_before" SMALLINT NOT NULL,
  "sent_at" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT "subscription_trial_reminders_pkey" PRIMARY KEY ("subscription_id", "days_before"),
  CONSTRAINT "subscription_trial_reminders_subscription_id_fkey"
    FOREIGN KEY ("subscription_id") REFERENCES "subscriptions"("id") ON DELETE CASCADE ON UPDATE CASCADE
);
