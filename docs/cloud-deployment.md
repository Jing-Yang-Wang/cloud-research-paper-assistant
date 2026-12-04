# Cloud Deployment Guide

## 1. Overview

This guide describes the deployment process for the Cloud Research Paper Assistant on AWS.

Terraform provisions the cloud infrastructure, while the application environment and services are configured on an Amazon EC2 instance.

The current deployment uses AWS Systems Manager for remote administration and secure application access without opening public inbound ports.

## 2. Prerequisites

The following tools are required on the local development machine:

- Git
- AWS CLI v2
- Terraform
- AWS Session Manager Plugin
- Python 3.11 for local backend testing
- A configured AWS account
- A valid Gemini API key

The deployment uses the AWS region `us-east-2` and the local AWS CLI profile `cloud-final`.

## 3. Repository Structure

```text
cloud-research-paper-assistant/
├── backend/
├── frontend/
├── infra/
├── deployment/
├── docs/
├── .gitignore
└── README.md
```

The backend and cloud components were developed on separate feature branches. The structure above represents the intended integrated repository.

## 4. AWS Authentication

Authenticate the local AWS CLI:

```bash
aws login --profile cloud-final
```

Verify the AWS identity and region:

```bash
aws sts get-caller-identity --profile cloud-final
aws configure get region --profile cloud-final
```

AWS credentials must not be committed to Git.

## 5. Infrastructure Provisioning

Run the following commands from the repository root:

```bash
terraform -chdir=infra init
terraform -chdir=infra fmt
terraform -chdir=infra validate
terraform -chdir=infra plan
terraform -chdir=infra apply
```

Review the Terraform plan before approving any infrastructure changes.

Terraform provisions:

- VPC, public subnet and routing resources.
- Internet Gateway and Security Group.
- Private S3 bucket with server-side encryption.
- IAM role, policies and instance profile.
- EC2 instance with encrypted EBS storage.

Retrieve the infrastructure outputs:

```bash
terraform -chdir=infra output
```

Terraform state files must remain outside version control.

## 6. Gemini API Key Configuration

Create a Gemini API key using Google AI Studio.

In AWS Systems Manager Parameter Store, create a parameter with the following configuration:

| Setting | Value |
|---|---|
| Name | /cloud-research-paper-assistant/gemini-api-key |
| Tier | Standard |
| Type | SecureString |
| KMS key | alias/aws/ssm |
| Value | Valid Gemini API key |

The parameter value is configured separately from Terraform to avoid storing the secret in Terraform state.

The backend startup script retrieves the key at runtime using the EC2 instance role.

Never commit the API key to Git or include it in deployment packages.

## 7. Backend Deployment Package

Create a backend deployment archive containing only version-controlled source files.

For the current backend feature branch:

```bash
git fetch origin

git archive \
  --format=tar.gz \
  --output=/tmp/cloud-backend.tar.gz \
  origin/feature/backend-rag backend
```

After the branches are integrated, the archive can be created from the integrated branch instead.

Retrieve the S3 bucket name:

```bash
BUCKET=$(terraform -chdir=infra output -raw s3_bucket_name)
```

Upload the deployment archive:

```bash
aws s3 cp /tmp/cloud-backend.tar.gz \
  "s3://$BUCKET/deployment/cloud-backend.tar.gz" \
  --profile cloud-final \
  --region us-east-2
```

The deployment archive must not contain API keys, local virtual environments or generated database files.

## 8. EC2 Remote Access

Connect to EC2 through AWS Systems Manager:

```bash
aws ssm start-session \
  --target "$(terraform -chdir=infra output -raw ec2_instance_id)" \
  --profile cloud-final \
  --region us-east-2
```

The EC2 instance uses its IAM role for AWS service access. No local AWS CLI profile or static AWS credentials are required on the server.

## 9. Server Environment Setup

The tested server configuration is:

- Ubuntu 22.04 LTS
- x86_64 architecture
- EC2 t3.small
- 2 GB RAM
- 2 GB swap
- 20 GB encrypted gp3 EBS volume
- Python 3.11

Install the required system packages:

```bash
sudo apt update
sudo apt install -y nginx git curl unzip
```

Install AWS CLI v2 for Linux x86_64 and verify the installation:

```bash
aws --version
```

Install uv and Python 3.11:

```bash
curl -LsSf https://astral.sh/uv/install.sh \
  -o /tmp/uv-install.sh

sh /tmp/uv-install.sh

export PATH="$HOME/.local/bin:$PATH"

uv python install 3.11
```

For memory-intensive PDF processing, configure a 2 GB swap file if swap is not already configured.

Create the application directory:

```bash
sudo mkdir -p /opt/cloud-research-paper-assistant

sudo chown "$(id -u):$(id -g)" \
  /opt/cloud-research-paper-assistant
```

## 10. Backend Installation

On EC2, set `BUCKET` to the bucket name obtained from the Terraform output.

Download and extract the backend package:

```bash
cd /opt/cloud-research-paper-assistant

aws s3 cp \
  "s3://$BUCKET/deployment/cloud-backend.tar.gz" \
  /tmp/cloud-backend.tar.gz \
  --region us-east-2

tar -xzf /tmp/cloud-backend.tar.gz

cd backend
```

Create the Python virtual environment and install dependencies:

```bash
uv venv --python 3.11 .venv

source .venv/bin/activate

uv pip install -r requirements.txt

uv pip check
```

Create the backend environment configuration:

```bash
cp .env.example .env
```

Configure the following environment variables in `.env`:

```dotenv
AWS_REGION=us-east-2
S3_BUCKET_NAME=YOUR_S3_BUCKET_NAME
S3_PREFIX=uploads/
MAX_UPLOAD_MB=20
LLM_API_KEY=
LLM_MODEL=gemini-3.5-flash-lite
LLM_FALLBACK_MODEL=gemini-3.5-flash
```

Retain the other required settings from `.env.example`.

The Gemini API key is intentionally left empty in `.env` because the startup script retrieves it from Parameter Store.

The backend uses local persistent storage for ChromaDB, SQLite and the embedding model.

## 11. Backend Service Configuration

The repository contains the following deployment files:

```text
deployment/
├── start.sh
├── cloud-research-backend.service
└── nginx.conf
```

Transfer these configuration files to EC2 using an authorized deployment mechanism.

Install `start.sh` at:

```text
/opt/cloud-research-paper-assistant/backend/start.sh
```

Set its execution permission:

```bash
sudo chmod 755 \
  /opt/cloud-research-paper-assistant/backend/start.sh
```

Install `cloud-research-backend.service` at:

```text
/etc/systemd/system/cloud-research-backend.service
```

Validate and activate the service:

```bash
sudo systemd-analyze verify \
  /etc/systemd/system/cloud-research-backend.service

sudo systemctl daemon-reload

sudo systemctl enable --now cloud-research-backend
```

Verify the backend:

```bash
sudo systemctl is-active cloud-research-backend

curl http://127.0.0.1:8000/api/health
```

Expected health response:

```json
{
  "status": "ok",
  "mock": false,
  "version": "0.1.0"
}
```

Check service logs:

```bash
sudo journalctl \
  -u cloud-research-backend \
  -n 30 \
  --no-pager
```

A successful startup should report that the Gemini API key was loaded and the application startup completed.

## 12. Frontend Deployment

On the local machine, package the frontend:

```bash
tar -czf /tmp/cloud-frontend.tar.gz \
  -C frontend app.js index.html style.css
```

Upload the package to S3:

```bash
aws s3 cp /tmp/cloud-frontend.tar.gz \
  "s3://$BUCKET/deployment/cloud-frontend.tar.gz" \
  --profile cloud-final \
  --region us-east-2
```

On EC2, download and extract the package:

```bash
aws s3 cp \
  "s3://$BUCKET/deployment/cloud-frontend.tar.gz" \
  /tmp/cloud-frontend.tar.gz \
  --region us-east-2

sudo mkdir -p /var/www/cloud-research-assistant

sudo tar -xzf /tmp/cloud-frontend.tar.gz \
  -C /var/www/cloud-research-assistant/
```

The frontend does not require Node.js, npm or a separate build process.

## 13. Nginx Configuration

Install the repository's `deployment/nginx.conf` at:

```text
/etc/nginx/sites-available/cloud-research-assistant
```

Enable the website:

```bash
sudo ln -s \
  /etc/nginx/sites-available/cloud-research-assistant \
  /etc/nginx/sites-enabled/cloud-research-assistant

sudo rm -f /etc/nginx/sites-enabled/default
```

Validate and activate Nginx:

```bash
sudo nginx -t

sudo systemctl enable --now nginx

sudo systemctl reload nginx
```

Verify the frontend and reverse proxy:

```bash
curl -I http://127.0.0.1/

curl http://127.0.0.1/api/health
```

The frontend should return HTTP 200, and the API health endpoint should return a successful JSON response.

## 14. Accessing the Application

From the local machine, establish SSM port forwarding:

```bash
aws ssm start-session \
  --target "$(terraform -chdir=infra output -raw ec2_instance_id)" \
  --document-name AWS-StartPortForwardingSession \
  --parameters '{"portNumber":["80"],"localPortNumber":["8080"]}' \
  --profile cloud-final \
  --region us-east-2
```

Keep the terminal session running.

Open the application in a browser:

```text
http://127.0.0.1:8080/
```

Safari was successfully used for end-to-end testing on macOS.

If Chrome returns an unexpected 404 response, verify the connection using curl and try Safari. The underlying Chrome-specific issue has not been fully diagnosed.

## 15. Application Verification

Perform the following smoke tests:

1. Verify that the frontend displays an online backend status.
2. Upload a non-sensitive PDF document.
3. Wait until the document status becomes ready.
4. Verify the page count and text chunk count.
5. Submit a question about the document.
6. Verify that the AI returns an answer and source references.
7. Confirm that the original PDF is stored in Amazon S3.

Detailed test results are recorded in `docs/integration-testing.md`.

## 16. Application Updates

Frontend updates follow this workflow:

```text
Modify source code
        ↓
Create deployment archive
        ↓
Upload archive to Amazon S3
        ↓
Download archive on EC2
        ↓
Extract files into the Nginx website directory
        ↓
Verify application functionality
```

Static frontend updates do not normally require a backend or Nginx restart.

When JavaScript files change, update the resource version in `index.html` to prevent browsers from loading stale cached files.

Backend updates may require dependency installation and a service restart:

```bash
sudo systemctl restart cloud-research-backend
```

Preserve existing document databases and application data during backend updates.

## 17. Troubleshooting

| Issue | Diagnostic Action |
|---|---|
| AWS authentication expired | Run aws login with the local profile |
| SSM session disconnected | Reconnect from the local machine |
| Backend unavailable | Check systemd status and journal logs |
| Gemini authentication failure | Verify the Parameter Store value without exposing the secret |
| Nginx configuration error | Run sudo nginx -t |
| Browser returns 404 | Test localhost access using curl and an alternative browser |
| PDF upload fails | Check file size, Nginx logs and backend logs |
| JavaScript changes not visible | Update the resource version and reload the browser |

## 18. Cost Management and Cleanup

The project uses an AWS monthly budget of $25 for cost monitoring.

When the application is not needed, the EC2 instance may be stopped to reduce compute charges.

EBS storage, S3 storage and other applicable resources may continue to incur charges while EC2 is stopped.

After the final demonstration and grading requirements are satisfied, review all project resources and remove those that are no longer required.

Terraform-managed resources can be reviewed using:

```bash
terraform -chdir=infra plan -destroy
```

Only perform infrastructure destruction after confirming that all required documents, deployment artifacts and application data have been backed up.

The S3 bucket is configured with force_destroy disabled. Stored objects must be handled explicitly before the bucket can be deleted.

The manually created Parameter Store parameter and AWS budget require separate review.

## 19. Deployment Limitations

The current deployment combines Terraform-managed infrastructure with manual application installation and configuration.

The startup script, systemd service and Nginx configuration are version-controlled, but the entire deployment process has not yet been automated or independently reproduced on a second EC2 instance.

Future improvements may include automated provisioning, CI/CD pipelines, public HTTPS access, application authentication and managed persistent databases.