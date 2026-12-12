cd ~
mkdir -p sg_rush_hour
cloudshell workspace sg_rush_hour


uv venv .venv
source .venv/bin/activate

uv pip install --no-cache google-adk==2.5.0 google-agents-cli==1.2.1

uvx google-agents-cli setup --workspace

uv --version
agy --version
adk --version
agents-cli --version

unset CLOUDSDK_CORE_PROJECT
PS3="Select your project (e.g. 1): "
select PROJECT_ID in $(gcloud projects list --format="value(projectId)"); do
  [ -n "$PROJECT_ID" ] && gcloud config set project "$PROJECT_ID" && break
done

gcloud services enable \
  run.googleapis.com \
  aiplatform.googleapis.com \
  modelarmor.googleapis.com


gcloud config get-value project

export PROJECT_ID=$(gcloud config get-value project)
export DEPLOY_LOCATION="asia-southeast1"
cat <<EOF > .env
GOOGLE_GENAI_USE_ENTERPRISE=true
GOOGLE_CLOUD_PROJECT=${PROJECT_ID}
GOOGLE_CLOUD_LOCATION=global
DEPLOY_LOCATION=${DEPLOY_LOCATION}
EOF


/model to change the model

