# AWS Serverless Capstone: Guestbook & Visitor Counter

A complete, from-scratch serverless web app built entirely in the AWS Management Console:

**Route 53 → API Gateway → Lambda → DynamoDB**, with **S3 + CloudFront** hosting a static frontend.

Visitors can see a live visitor counter and sign a public guestbook. Four separate Lambda functions
each handle one job — a clean, real-world example of a serverless request path and a great capstone
for demonstrating every core AWS serverless service in one project.

> This README is written as a teaching script: follow it top to bottom, in order. Each Part builds on
> the one before it, and there's a quick test at the end of most Parts so you catch mistakes early
> instead of at the very end.

---

## Table of Contents

1. [Architecture](#1-architecture)
2. [Prerequisites](#2-prerequisites)
3. [Cost Expectations](#3-cost-expectations)
4. [Part 1 — Register a Domain in Route 53](#part-1--register-a-domain-in-route-53)
5. [Part 2 — Create the DynamoDB Tables](#part-2--create-the-dynamodb-tables)
6. [Part 3 — Write & Deploy the Lambda Functions](#part-3--write--deploy-the-lambda-functions)
7. [Part 4 — Build the HTTP API in API Gateway](#part-4--build-the-http-api-in-api-gateway)
8. [Part 5 — Request ACM Certificates](#part-5--request-acm-certificates)
9. [Part 6 — API Gateway Custom Domain](#part-6--api-gateway-custom-domain)
10. [Part 7 — Upload the Static Site to S3](#part-7--upload-the-static-site-to-s3)
11. [Part 8 — CloudFront Distribution with OAC](#part-8--cloudfront-distribution-with-oac)
12. [Part 9 — Point Route 53 at CloudFront](#part-9--point-route-53-at-cloudfront)
13. [Part 10 — End-to-End Test](#part-10--end-to-end-test)
14. [Part 11 — Teardown / Cleanup](#part-11--teardown--cleanup)
15. [Appendix: Troubleshooting](#appendix-troubleshooting)
16. [Appendix: Ideas to Extend This Project](#appendix-ideas-to-extend-this-project)

---

## 1. Architecture

![Architecture diagram](diagram/Serverless.png)

**Request flow, in plain English:**

1. A visitor's browser resolves `yourdomain.com` via **Route 53**, which points (via an Alias record)
   at a **CloudFront** distribution.
2. CloudFront serves the static site (`index.html`, `style.css`, `script.js`) from a **private S3
   bucket**, using **Origin Access Control (OAC)** so the bucket itself is never publicly reachable.
3. The page's JavaScript calls `api.yourdomain.com`, which Route 53 resolves (via another Alias
   record) to an **API Gateway HTTP API**.
4. API Gateway routes each request (`GET /visitors`, `GET /comments`, `POST /comments`,
   `DELETE /comments/{id}`) to its own **Lambda function**.
5. Each Lambda talks to **DynamoDB** — either the `VisitorCounter` table or the `GuestbookComments`
   table — using a least-privilege IAM role that only allows the exact actions that function needs.

**Why these specific choices (2026 best practice notes):**

- **HTTP API, not REST API**, in API Gateway — roughly 70% cheaper per request and lower latency.
  We don't need REST-API-only features like request-schema validation or usage-plan API keys here.
- **CloudFront + OAC in front of S3**, instead of S3's native "static website hosting" endpoint — S3
  website endpoints don't support HTTPS at all, and OAC lets us keep the bucket fully private.
- **Two separate ACM certificates**: one in `us-east-1` for CloudFront (CloudFront only accepts
  certs from that region, regardless of where your S3 bucket lives), and one in your API's own
  region (`ap-south-1` in this guide) for the API Gateway custom domain.
- **Route 53 Alias records** (not CNAMEs) point at both CloudFront and API Gateway — Alias records
  are free to query and required for pointing at the zone apex (`yourdomain.com` with no subdomain).
- **One Lambda per responsibility.** It would be technically possible to cram all four routes into a
  single Lambda with an if/else router, but separate functions give you independent scaling,
  independent least-privilege IAM roles, and much easier debugging — each function shows up as its
  own entry in CloudWatch Logs.

---

## 2. Prerequisites

- An AWS account with billing/payment set up.
- Comfort navigating the AWS Management Console (no CLI or IaC tooling required for this build).
- **Set a billing alarm before you start.** Console → search "Billing" → **Billing and Cost
  Management** → **Budgets** → create a budget alert (e.g. $5). This project is nearly free, but it's
  good practice, especially before you register a domain.
- Pick a working AWS Region and use it consistently for every resource in this guide (this README
  uses `ap-south-1` (Mumbai) in examples). The one exception is CloudFront's certificate, which must
  always be requested in `us-east-1` regardless of your chosen region — see Part 5.

---

## 3. Cost Expectations

| Resource | Typical cost for this project |
|---|---|
| Domain registration (Route 53) | ~$12–$15/year depending on TLD (`.com`, `.net`, etc.) |
| Route 53 hosted zone | $0.50/month per hosted zone |
| Route 53 DNS queries | First 1B queries/month: ~$0.40 per million — negligible for a demo |
| Lambda | Free tier: 1M requests + 400,000 GB-seconds/month |
| DynamoDB (on-demand) | Free tier: 25 GB storage, 2.5M read/write request units/month |
| API Gateway (HTTP API) | Free tier: 1M requests/month for the first 12 months, then ~$1/million |
| S3 | Free tier: 5 GB storage, 20,000 GET / 2,000 PUT requests/month |
| CloudFront | Free tier: 1 TB data transfer out + 10M requests/month |
| ACM certificates | Free, always |

**Bottom line:** for a demo/course project, the only real recurring cost is the domain (~$1/month
amortized) and the hosted zone ($0.50/month). Everything else should stay inside the AWS Free Tier
unless your video goes unexpectedly viral. **Do the teardown in [Part 11](#part-11--teardown--cleanup)
when you're done recording** to stop the domain/hosted-zone charges (or keep the domain if you plan
to reuse it for the next project).

---

## Part 1 — Register a Domain in Route 53

1. Console → search **Route 53** → **Domains** → **Registered domains** → **Register domain**.
2. Search for a domain (e.g. `yourname-serverless-demo.com`). Pick something cheap — `.com` is
   usually $12–14/year; `.click`, `.xyz`, etc. can be under $5/year and work identically for this
   project.
3. Add it to the cart, fill in registrant contact info, and complete the purchase.
4. Registration can take a few minutes up to a couple hours to finish. Route 53 **automatically
   creates a public Hosted Zone** for the domain once registration completes — you don't need to
   create one manually.
5. While you wait, note your **Hosted Zone ID** (Route 53 → **Hosted zones** → click your domain) —
   you'll use it in later parts.

> **Don't own a domain and don't want to buy one right now?** You can still follow this whole guide —
> skip the Route 53 alias steps in Parts 6 and 9, and use the raw API Gateway invoke URL and the
> `*.cloudfront.net` domain CloudFront gives you for free instead of a custom domain. Everything else
> (Lambda, DynamoDB, API Gateway, S3, CloudFront) works identically either way.

---

## Part 2 — Create the DynamoDB Tables

We need two tables.

### Table 1: `VisitorCounter`

1. Console → **DynamoDB** → **Tables** → **Create table**.
2. Table name: `VisitorCounter`
3. Partition key: `counterId` (String)
4. No sort key.
5. Table settings: **Default settings** (this uses on-demand capacity — you pay per request, ideal
   for unpredictable demo traffic).
6. Create table.
7. Once it's active, open the table → **Explore table items** → **Create item**, and add a single
   seed item:
   - `counterId` (String): `global`
   - `visitCount` (Number): `0`

This single "global" row is what every visit atomically increments — a very common real-world
DynamoDB pattern for counters (likes, views, votes, etc.).

### Table 2: `GuestbookComments`

1. **Create table** again.
2. Table name: `GuestbookComments`
3. Partition key: `commentId` (String)
4. No sort key.
5. Default settings → **Create table**.

No seed data needed here — comments get created by the `post_comment` Lambda.

**Design notes worth explaining on camera:** `commentId` is a randomly generated UUID (created in
the `post_comment` function), so there's no risk of two visitors' comments colliding. We store a
`timestamp` attribute (epoch milliseconds) on each comment and sort in application code — for a
larger, production guestbook you'd instead add a Global Secondary Index sorted by `timestamp` and
`Query` it, rather than `Scan` the whole table.

---

## Part 3 — Write & Deploy the Lambda Functions

You'll create **four** Lambda functions. The code for each already exists in this project under
`lambda/<function-name>/lambda_function.py` — paste it into the console code editor for the matching
function.

For each function below, repeat this same general process:

1. Console → **Lambda** → **Create function**.
2. Choose **Author from scratch**.
3. Function name: (see table below)
4. Runtime: **Python 3.13**
5. Architecture: `x86_64` (default is fine).
6. Under **Permissions** → **Change default execution role** → **Create a new role with basic
   Lambda permissions** (this gives it `AWSLambdaBasicExecutionRole`, i.e. CloudWatch Logs access).
7. **Create function**.
8. In the **Code** tab, replace the default `lambda_function.py` contents with the matching file
   from this project's `lambda/` folder, then **Deploy**.
9. In the **Configuration** tab → **Environment variables**, add the variables listed below.
10. In the **Configuration** tab → **Permissions** → click the execution role name (opens IAM in a
    new tab) → **Add permissions** → **Create inline policy** → **JSON** tab → paste the matching
    file from `iam-policies/`, replacing `REGION` and `ACCOUNT_ID` with your own (your account ID is
    visible in the top-right account menu in the console) → name it and save.

| Function name | Source file | Environment variables | IAM policy file |
|---|---|---|---|
| `get_visitor_count` | `lambda/get_visitor_count/lambda_function.py` | `VISITOR_TABLE_NAME=VisitorCounter`, `ALLOWED_ORIGIN=https://yourdomain.com` | `iam-policies/get_visitor_count-policy.json` |
| `get_comments` | `lambda/get_comments/lambda_function.py` | `COMMENTS_TABLE_NAME=GuestbookComments`, `ALLOWED_ORIGIN=https://yourdomain.com` | `iam-policies/get_comments-policy.json` |
| `post_comment` | `lambda/post_comment/lambda_function.py` | `COMMENTS_TABLE_NAME=GuestbookComments`, `ALLOWED_ORIGIN=https://yourdomain.com` | `iam-policies/post_comment-policy.json` |
| `delete_comment` | `lambda/delete_comment/lambda_function.py` | `COMMENTS_TABLE_NAME=GuestbookComments`, `ADMIN_KEY=<pick a secret string>`, `ALLOWED_ORIGIN=https://yourdomain.com` | `iam-policies/delete_comment-policy.json` |

> If you skipped domain registration, set `ALLOWED_ORIGIN=*` for now (see the CORS note in
> [Part 4](#part-4--build-the-http-api-in-api-gateway)) and tighten it later.

> `ADMIN_KEY` on `delete_comment` is your own made-up secret string (e.g. a long random password) —
> this is the "credential" that gates the delete endpoint. Remember it; you'll type it into the
> Admin Tools panel on the website to delete comments live on camera.

### Quick test — before moving on

For each function, use the **Test** tab in the console to invoke it directly with a sample event, to
confirm the code and permissions work before wiring up API Gateway.

**`get_visitor_count`** — test event can just be `{}`. Expected result: `visitCount` in
`VisitorCounter` increments by 1 each time you run it, and the response body looks like
`{"count": 1}`.

**`get_comments`** — test event `{}`. Expected: `{"statusCode": 200, "body": "[]", ...}` (empty
array, since no comments exist yet).

**`post_comment`** — test event:
```json
{
  "body": "{\"name\": \"Test User\", \"message\": \"Hello from the Lambda console!\"}"
}
```
Expected: `statusCode` 201 and a new item appears in `GuestbookComments`.

**`delete_comment`** — test event (use the `commentId` from the item you just created, and the
`ADMIN_KEY` value you set):
```json
{
  "headers": { "x-admin-key": "YOUR_ADMIN_KEY" },
  "pathParameters": { "id": "PASTE_A_REAL_COMMENT_ID_HERE" }
}
```
Expected: `statusCode` 200 and the item disappears from `GuestbookComments`.

---

## Part 4 — Build the HTTP API in API Gateway

1. Console → **API Gateway** → **Create API** → **HTTP API** → **Build**.
2. **Add integration** for each route (you'll do this 4 times — once per Lambda):
   - Integration type: **Lambda**
   - Lambda function: pick the matching function from Part 3
   - Method / path: see table below
3. After adding all four, click **Next**.
4. **Configure routes** — confirm all four show up with the right method + path + integration:

| Method | Path | Integration |
|---|---|---|
| GET | `/visitors` | `get_visitor_count` |
| GET | `/comments` | `get_comments` |
| POST | `/comments` | `post_comment` |
| DELETE | `/comments/{id}` | `delete_comment` |

5. **Configure stages** — keep the default `$default` stage with auto-deploy enabled (simplest for a
   demo; every change publishes immediately).
6. **Review and create**.

### Enable CORS

1. Open your new API → left nav **CORS** → **Configure**.
2. **Access-Control-Allow-Origin**: `https://yourdomain.com` (or `*` temporarily if you don't have a
   domain yet — just remember to tighten this later, since `*` allows any website to call your API).
3. **Access-Control-Allow-Methods**: `GET, POST, DELETE, OPTIONS`
4. **Access-Control-Allow-Headers**: `content-type, x-admin-key`
5. Save.

### Quick test — before moving on

Copy your API's **invoke URL** (shown at the top of the API's dashboard page, looks like
`https://abc123xyz.execute-api.ap-south-1.amazonaws.com`) and test each route with `curl` (or
Postman):

```bash
# Replace with your real invoke URL
API=https://abc123xyz.execute-api.ap-south-1.amazonaws.com

curl $API/visitors
curl $API/comments
curl -X POST $API/comments -H "Content-Type: application/json" \
  -d '{"name":"Curl Test","message":"Testing via curl"}'
curl -X DELETE $API/comments/PASTE_A_COMMENT_ID -H "x-admin-key: YOUR_ADMIN_KEY"
```

If all four return sensible JSON (not a 403 or 500), you're ready to move on.

---

## Part 5 — Request ACM Certificates

You need **two** certificates, in **two different regions** — this trips people up constantly, so
it's worth pausing on this on camera.

### Certificate 1: for CloudFront (must be in `us-east-1`)

1. Switch the region selector (top-right of console) to **US East (N. Virginia) `us-east-1`** — even
   if the rest of your project is in a different region. This is a hard CloudFront requirement.
2. Console → **Certificate Manager** → **Request certificate** → **Request a public certificate**.
3. Domain name: `yourdomain.com`. Click **Add another name** and also add `www.yourdomain.com` if
   you'd like `www` to work too.
4. Validation method: **DNS validation** (recommended).
5. Request.
6. On the certificate details page, click **Create records in Route 53** — since your hosted zone is
   already in Route 53, this button automatically creates the CNAME validation records for you.
7. Wait for status to change to **Issued** (usually a few minutes, occasionally up to 30).

### Certificate 2: for the API Gateway custom domain (same region as your API)

1. Switch the region selector back to **your API's region** (`ap-south-1` if that's where you
   built everything in Part 3–4). Note this still requires a **separate certificate object**
   covering `api.yourdomain.com`, even though it's a different region than Certificate 1.
2. **Request certificate** → public certificate.
3. Domain name: `api.yourdomain.com`.
4. DNS validation → **Create records in Route 53** → wait for **Issued**.

---

## Part 6 — API Gateway Custom Domain

1. Console → **API Gateway** → **Custom domain names** → **Create**.
2. Domain name: `api.yourdomain.com`.
3. Endpoint type: **Regional**.
4. ACM certificate: select the `api.yourdomain.com` certificate from Part 5.
5. **Security policy**: choose **TLS_1_2**. Avoid `TLS_1_0` — despite the name, that policy actually
   *allows* negotiation down to TLS 1.0/1.1, which are deprecated/insecure. Pick `TLS_1_3` instead only
   if you have no legacy-client compatibility concerns; either `TLS_1_2` or `TLS_1_3` is a safe, modern
   choice for this project.
6. **Mutual TLS authentication**: leave this **disabled**. mTLS requires every client to present its
   own signed certificate (via an uploaded truststore) — it's for service-to-service/B2B auth
   scenarios, not needed for a public demo site with browser/API clients.
7. Create.
8. On the new custom domain's **API mappings** tab → **Configure API mappings** → **Add new
   mapping**:
   - API: your HTTP API from Part 4
   - Stage: `$default`
   - Path: leave blank
9. Save.
10. Copy the **API Gateway domain name** shown on the custom domain's page (looks like
    `d-abc123xyz.execute-api.ap-south-1.amazonaws.com`) — you'll need it for the DNS record.
11. Console → **Route 53** → **Hosted zones** → your domain → **Create record**:
    - Record name: `api`
    - Record type: `A`
    - Toggle **Alias** on
    - Route traffic to: **Alias to API Gateway API** → your region → select the custom domain you
      just created
    - Save.

### Quick test — before moving on

DNS can take a few minutes to propagate. Once it does:

```bash
curl https://api.yourdomain.com/visitors
curl https://api.yourdomain.com/comments
```

Both should return the same JSON you saw when testing the raw invoke URL in Part 4.

---

## Part 7 — Upload the Static Site to S3

1. Console → **S3** → **Create bucket**.
2. Bucket name must be globally unique — e.g. `yourdomain-com-site` (bucket names can't contain
   dots the way a domain can, so don't literally name it `yourdomain.com`).
3. Region: same region you've used throughout.
4. **Object Ownership**: choose **ACLs disabled (Bucket owner enforced)** — the modern AWS-recommended
   default. Access to this bucket will be controlled entirely by the bucket policy CloudFront adds in
   Part 8, so legacy ACL grants aren't needed and just add confusion.
5. **Block all public access**: leave this **checked/enabled**. CloudFront will reach the bucket via
   OAC, not through public bucket access — this is the whole point of using OAC.
6. Create bucket.
7. Open the bucket → **Upload** → add the three files from this project's `website/` folder
   (`index.html`, `style.css`, `script.js`).
8. **Before uploading**, open `website/script.js` and replace the placeholder:
   ```js
   const API_BASE = "https://REPLACE_WITH_YOUR_API_URL";
   ```
   with your real API URL from Part 6 (or the raw invoke URL from Part 4 if you're skipping the
   custom domain):
   ```js
   const API_BASE = "https://api.yourdomain.com";
   ```
9. Upload.

---

## Part 8 — CloudFront Distribution with OAC

1. Console → **CloudFront** → **Create distribution**.
2. **Origin domain**: click into the field and select your S3 bucket — choose the **S3 bucket**
   option (this uses the REST endpoint under the hood, which is what supports HTTPS + OAC; avoid any
   option labeled "website endpoint").
3. **Origin access**: select **Origin access control settings (recommended)** → **Create new OAC** →
   accept the defaults → **Create**.
4. Back on the distribution form, you'll see a blue banner saying the bucket policy needs updating —
   click **Copy policy**, then note you'll paste it in step 7 (CloudFront also gives you a **Go to S3
   bucket permissions** shortcut button that does this for you automatically — use that if offered).
5. **Viewer protocol policy**: **Redirect HTTP to HTTPS**.
6. **Alternate domain name (CNAME)**: `yourdomain.com` (and `www.yourdomain.com` if you requested
   that in the cert).
7. **Custom SSL certificate**: select the `yourdomain.com` certificate from Part 5 (only certs from
   `us-east-1` will appear here — if you don't see yours, double check you requested it in the right
   region).
8. **Default root object**: `index.html`.
9. **Create distribution**.
10. If the banner in step 4 didn't auto-update your bucket policy, go to **S3** → your bucket →
    **Permissions** → **Bucket policy** → **Edit** → paste the policy CloudFront generated (it grants
    `cloudfront.amazonaws.com` `s3:GetObject`, scoped to this specific distribution's ARN via a
    condition) → **Save**.

Distribution deployment takes 5–15 minutes. You can test with the distribution's own
`*.cloudfront.net` domain name (shown on the distribution's detail page) while you wait for DNS.

---

## Part 9 — Point Route 53 at CloudFront

1. Console → **Route 53** → **Hosted zones** → your domain → **Create record**.
2. Record name: leave blank (this creates a record for the bare/apex domain, `yourdomain.com`).
3. Record type: `A`.
4. Toggle **Alias** on.
5. Route traffic to: **Alias to CloudFront distribution** → select your distribution.
6. Save.
7. (Optional) Repeat with record name `www` if you added `www.yourdomain.com` to your cert and
   CloudFront alternate domain names.

DNS propagation is usually fast with Route 53 (often under a minute, occasionally up to a few
minutes) since you're both the registrar and the DNS host.

---

## Part 10 — End-to-End Test

1. Visit `https://yourdomain.com` in a browser.
2. Confirm the page loads over **HTTPS** with a valid padlock.
3. The visitor counter should show a number and increment by 1 each time you reload.
4. Open DevTools → **Network** tab, reload, and point out on camera the live `fetch` calls to
   `api.yourdomain.com/visitors` and `/comments` — this is a great moment to visually show students
   the whole architecture working together.
5. Fill in the guestbook form and submit — confirm your comment appears in the list immediately.
6. Open the **Admin Tools** panel, paste in your `ADMIN_KEY`, and delete the comment you just made —
   confirm it disappears.
7. Check **CloudWatch Logs** (Console → **CloudWatch** → **Log groups** → `/aws/lambda/<function
   name>`) for each function to show students the actual execution logs behind each request.

If everything above works, the capstone is complete end-to-end.

---

## Part 11 — Teardown / Cleanup

Do this after recording (or whenever you're done), in this order, to avoid dependency errors and
stop ongoing charges:

1. **CloudFront**: select your distribution → **Disable** → wait until status shows "Deployed" with
   state disabled → then **Delete**.
2. **S3**: open the bucket → **Empty** (confirm) → then **Delete bucket**.
3. **API Gateway**: delete the custom domain name, then delete the HTTP API itself.
4. **Lambda**: delete all four functions.
5. **DynamoDB**: delete both tables (`VisitorCounter`, `GuestbookComments`).
6. **Route 53**: delete the `A` alias records you created (`api`, apex, `www` if used). Leave the
   `NS`/`SOA` records — those are managed automatically.
7. **ACM**: delete both certificates (in their respective regions) — deletion is blocked while a
   cert is still attached to CloudFront/API Gateway, so do this after steps 1 and 3.
8. **Route 53 hosted zone**: delete it if you're also giving up the domain; keep it if you plan to
   reuse the domain for a future project (the $0.50/month hosted-zone charge continues either way
   as long as the zone exists).
9. **Domain registration**: this is not refundable and Route 53 will keep renewing it annually unless
   you disable auto-renew (Route 53 → **Registered domains** → your domain → turn off
   **Auto renew**) before the next renewal date.
10. Double-check the **Billing** console the next day to confirm nothing unexpected is still
    accruing.

---

## Appendix: Troubleshooting

**CORS errors in the browser console (`No 'Access-Control-Allow-Origin' header...`)**
Check API Gateway → your API → **CORS** settings match your site's exact origin (scheme + domain,
no trailing slash). Also confirm each Lambda's `CORS_HEADERS` includes `Access-Control-Allow-Origin`
in its own response — API Gateway's CORS config handles preflight `OPTIONS` requests, but your
Lambda's actual response headers matter too for HTTP APIs with Lambda proxy integration.

**403 Forbidden / `<Error><Code>AccessDenied</Code></Error>` loading the site from CloudFront**
Two common causes, check both:
1. The S3 bucket policy wasn't updated for OAC. Re-check Part 8, step 10 — the bucket policy must
   explicitly allow `cloudfront.amazonaws.com` with a `SourceArn` condition matching your distribution
   (verify the distribution ID in the policy actually matches your distribution's ID).
2. **Default root object isn't set.** If you're requesting the bare domain (`https://xyz.cloudfront.net/`
   with nothing after it) and get `AccessDenied` even though the bucket policy looks correct, check
   Part 8, step 8 — CloudFront needs **Default root object** set to `index.html` to know what to fetch
   for `/`. Without it, CloudFront asks S3 for the "root" itself, which isn't a real object, and S3
   returns `AccessDenied` (not a 404) so it doesn't leak object existence on a private bucket.

**502/500 from API Gateway**
Check CloudWatch Logs for the specific Lambda — usually a missing environment variable (e.g. you
forgot `COMMENTS_TABLE_NAME`) or a typo in the DynamoDB table name.

**"AccessDeniedException" in Lambda logs when calling DynamoDB**
The IAM inline policy either wasn't attached, or the `Resource` ARN has the wrong region/account
ID/table name. Double check against `iam-policies/*.json`.

**DNS not resolving / cert stuck in "Pending validation"**
Give it up to 30–60 minutes. If a cert is still pending after an hour, check that the CNAME
validation records actually landed in the right hosted zone (Route 53 → hosted zone → look for a
record starting with `_` matching the cert's validation name).

**Comment saves to DynamoDB but doesn't show on the page / 500 Internal Server Error on `/comments`**
`get_comments` uses `table.scan()`, and DynamoDB returns numeric attributes (like `timestamp`) as
Python `Decimal` objects — `json.dumps()` can't serialize `Decimal` by default, so the function throws
an unhandled exception and API Gateway returns a 500, even though the earlier `POST` already wrote the
item successfully. Fix: `get_comments/lambda_function.py` includes a `_DecimalEncoder` class
(`json.JSONEncoder` subclass that converts `Decimal` → `int`/`float`) — make sure `json.dumps(items,
cls=_DecimalEncoder)` is used, not plain `json.dumps(items)`.

**Custom domain works but shows the wrong content / old version**
CloudFront caches aggressively. After updating files in S3, create a CloudFront **invalidation**
(distribution → **Invalidations** tab → **Create invalidation** → path `/*`) to force it to refetch.

---

## Appendix: Ideas to Extend This Project

Good hooks for a follow-up video:

- **Real authentication** — replace the `x-admin-key` shared secret with Amazon Cognito + a Lambda
  authorizer, so only signed-in admins can delete comments.
- **Rate limiting / abuse protection** — add AWS WAF in front of CloudFront and/or API Gateway
  throttling to stop guestbook spam.
- **Infrastructure as Code** — rebuild this same architecture with AWS SAM or CDK so it's
  one-command deployable, and compare the experience to clicking through the console.
- **CI/CD** — auto-deploy the frontend to S3 and the Lambda code on every git push, using GitHub
  Actions or CodePipeline.
- **Single-table DynamoDB design** — combine both tables into one using a partition-key prefix
  pattern (`COUNTER#global`, `COMMENT#<uuid>`), a common advanced DynamoDB technique worth a
  dedicated video.
- **Observability** — add X-Ray tracing across API Gateway → Lambda → DynamoDB to visualize the
  full request path.
