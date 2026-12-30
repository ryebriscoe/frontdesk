# AWS Setup

Every AWS step done by hand, in order, so task 2.1 can bring it into Terraform. If it is not here, it did not happen (`DESIGN.md` section 17).

**No account ID, email, or secret in this file.** `<ACCOUNT_ID>` and `<ALERT_EMAIL>` stand in for them. Everything is in `us-east-2` (Ohio) unless it says global.

---

## 1. Terraform state bucket (December 22, 2026)

Made in the S3 console, before the switch to CLI commands. Used from task 2.1. Empty until then.

| Setting | Value |
|---|---|
| Name | `frontdesk-tfstate-<ACCOUNT_ID>` |
| Region | `us-east-2` |
| Object ownership | Bucket owner enforced (ACLs off) |
| Block all public access | On, all four |
| Versioning | On |
| Encryption | SSE-S3 |
| Object Lock | Off |

## 2. $1 budget alert (December 30, 2026, global)

Emails Ariya when the month's actual cost goes over $1. It counts usage before credits, so credits cannot hide a problem. It only warns. The kill switch that stops the API is added before the first deploy (1.3).

`budget.json`:

```json
{
  "BudgetName": "frontdesk-monthly",
  "BudgetLimit": { "Amount": "1", "Unit": "USD" },
  "TimeUnit": "MONTHLY",
  "BudgetType": "COST",
  "CostTypes": { "IncludeCredit": false, "IncludeRefund": false }
}
```

`alert.json`:

```json
[
  {
    "Notification": {
      "NotificationType": "ACTUAL",
      "ComparisonOperator": "GREATER_THAN",
      "Threshold": 100,
      "ThresholdType": "PERCENTAGE"
    },
    "Subscribers": [{ "SubscriptionType": "EMAIL", "Address": "<ALERT_EMAIL>" }]
  }
]
```

```
aws budgets create-budget --account-id <ACCOUNT_ID> --budget file://budget.json --notifications-with-subscribers file://alert.json
```

Check it:

```
aws budgets describe-budget --account-id <ACCOUNT_ID> --budget-name frontdesk-monthly
```
