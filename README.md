# Terraform on AWS - EP03: State Locking

**DevOps Made Easy — Real DevOps. Real Solutions. Real Fast.**

Reproduce actual S3 locking contention using two terminals, observe a lock timeout, then release the lock normally. No managed infrastructure is created, and the demo does not modify the EP02 state key.

## Prerequisites

- Terraform 1.10 or newer, AWS CLI v2 and Git ([EP00](https://github.com/devopsmadeeasy-yt/terraform-aws-setup)).
- An authorized AWS CLI profile ([EP01](https://github.com/devopsmadeeasy-yt/terraform-aws-auth)).
- The private, versioned S3 lab bucket from [EP02](https://github.com/devopsmadeeasy-yt/terraform-aws-state). Use your disposable lab bucket, not a production backend.

Native S3 locking uses a sibling object ending in `.tflock`; Terraform manages it automatically. Bucket versioning protects historical state; locking protects against competing Terraform operations. These are distinct safeguards.

## 1. Configure an isolated demo

Run in terminal A on macOS or Linux:

```bash
cd ~
git clone https://github.com/devopsmadeeasy-yt/terraform-aws-locking.git
cd ~/terraform-aws-locking
export AWS_PROFILE=dev
aws sts get-caller-identity
```

Replace `dev` with your profile and confirm the intended account and identity. For an expired SSO session, see EP01. Use the exact bucket created in EP02; customize the prefix if you chose a different one.

```bash
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
BUCKET="devops-made-easy-tfstate-${ACCOUNT_ID}"
REGION="us-west-2"
KEY="ep03-locking/terraform.tfstate"

aws s3api list-objects-v2 \
  --bucket "$BUCKET" --region "$REGION" \
  --expected-bucket-owner "$ACCOUNT_ID" \
  --prefix "$KEY" --query 'Contents[].Key'
```

Confirm the account ID, bucket name and region. The list should contain no objects. If it returns state or a lock, **stop** and choose a new unused demo key; never use EP02's `aws-auth/terraform.tfstate` key. The check is for a new disposable lab, not a guarantee about historical versions. Stop on errors.

```bash
terraform init \
  -backend-config="bucket=$BUCKET" \
  -backend-config="region=$REGION" \
  -backend-config="key=$KEY"
terraform workspace show
terraform plan
```

Expected workspace: `default`. If not, stop and investigate instead of using a different state path. The plan should propose only the new `lock_demo` output, with no managed resources. If a prior run already recorded the output, choose a fresh unused demo key in a fresh clone (do not migrate or reconfigure an existing state without review). Both terminals must target the same bucket, key and workspace. No AWS provider is needed for this output-only config.

## 2. Terminal A — hold the lock

```bash
terraform apply
```

Review the plan. It must show only the output addition, with no resource changes. **Leave the interactive approval prompt open.** Do not enter `yes`. Terraform holds the state lock while this operation is active.

## 3. Terminal B — reproduce contention

Open another terminal. Select the same profile and directory:

```bash
cd ~/terraform-aws-locking
export AWS_PROFILE=dev
terraform plan -lock-timeout=5s
```

Expected: Terraform cannot acquire the state lock while terminal A holds it. The error normally includes lock information such as ID, operation, owner and timestamp. Treat identity details as sensitive. A permissions error is not proof of contention; check permissions and exact backend configuration if the expected lock information is missing.

Optional: inspect only metadata for the live lock object. Set the same `BUCKET`, `REGION`, `ACCOUNT_ID` and `KEY` values from terminal A first, then run:

```bash
aws s3api head-object \
  --bucket "$BUCKET" --region "$REGION" \
  --expected-bucket-owner "$ACCOUNT_ID" \
  --key "${KEY}.tflock"
```

Do not print its contents in a public video. Do not edit or delete the object manually.

## 4. Wait, don't bypass

In terminal B, retry with time to wait for a normal release:

```bash
terraform plan -lock-timeout=60s
```

While B waits, return to terminal A and type `no` at the approval prompt. The apply cancels, Terraform releases the lock, and B can acquire it and produce the output-only plan. If B times out before A releases, retry the plan once A has exited. No changes need to be applied for this exercise.

## 5. Real-world recovery checklist

If a lock fails to release:

1. Confirm you're in the correct account, bucket, key, and workspace.
2. Check the lock information and your CI/job history. If another process is still active, wait or coordinate with its owner. Never unlock another active writer.
3. Only for **your own confirmed stale lock** after the operation has terminated and normal unlocking failed, run the interactive command below with the exact lock ID Terraform reports:

```bash
terraform force-unlock LOCK_ID
```

Replace the placeholder with your actual lock ID. Review the prompt; don't pass `-force` in this tutorial. This removes the lock, not the state, and does not repair corrupted state. Re-run `terraform plan` once safe. Never disable locking with `-lock=false` to work around contention.

## IAM permissions

The backend identity needs `s3:ListBucket` on the bucket, `s3:GetObject` and `s3:PutObject` on the demo state path, and `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject` on the sibling lock object. Scope permissions to the lab paths and any required workspace-listing prefixes. Do not grant delete permission on the state object merely for lock release. S3 API charges may apply.

## CI and cleanup

CI checks formatting and validates the configuration with backend initialization disabled. It also runs the contention/release sequence against a disposable local backend as an offline smoke test. It does not authenticate to AWS or test the S3 backend against a real bucket.

Both terminals should finish; leave the EP02 bucket and its state alone. No state change is required by the demo. Don't run destroy or delete the bucket to clean up a lock. If you accidentally applied the output, the dedicated demo state remains an isolated state object; retire it only after confirming that no resources or needed state are associated with it.

**Next:** EP04 — AWS State Recovery.

References: [S3 backend](https://developer.hashicorp.com/terraform/language/backend/s3) · [State locking](https://developer.hashicorp.com/terraform/language/state/locking) · [Plan options](https://developer.hashicorp.com/terraform/cli/commands/plan) · [Force-unlock](https://developer.hashicorp.com/terraform/cli/commands/force-unlock)
