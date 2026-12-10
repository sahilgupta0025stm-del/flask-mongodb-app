# FarAlpha Intern Assignment -- Flask + MongoDB on Kubernetes

> **Status:** The deployed API validates writes, paginates reads, supports per-document operations, and exposes database-aware readiness checks. The Docker image and runtime evidence are refreshed for this implementation.

## 1. Project overview

This project deploys a Python Flask application connected to MongoDB on
a local Kubernetes cluster using Minikube.

The Flask API provides:

- `GET /` -- returns a welcome message and UTC timestamp.
- `POST /data` -- validates and inserts one JSON object, returning its MongoDB ID.
- `GET /data?limit=25&offset=0` -- returns a bounded page and total count.
- `GET /data/<id>` and `DELETE /data/<id>` -- read or remove one document.
- `GET /health/live` and `GET /health/ready` -- separate process liveness from MongoDB readiness.

Writes accept JSON objects up to 1 MB. List pages default to 25 documents
and are capped at 100. MongoDB failures return HTTP 503 without exposing
connection details.

Kubernetes resources used: - Flask Deployment with at least 2
replicas. - Flask ClusterIP Service, accessed locally using
`kubectl port-forward`. - MongoDB StatefulSet with authentication
enabled. - MongoDB ClusterIP Service (internal cluster access only). -
PersistentVolume (PV) and PersistentVolumeClaim (PVC) for MongoDB
data. - HorizontalPodAutoscaler (HPA) targeting 70% average CPU
utilization, with a minimum of 2 and maximum of 5 Flask replicas. -
Kubernetes Secret for MongoDB credentials.

## 2. Architecture

``` text
Local machine / Browser / PowerShell
              |
       kubectl port-forward
              |
       Flask Kubernetes Service
              |
       Flask Deployment (2–5 pods)
              |
       MongoDB Service (ClusterIP)
              |
       MongoDB StatefulSet (1 pod)
              |
          PVC -> PV
```

Flask connects to MongoDB through the Kubernetes Service DNS name
`mongodb`, not through `localhost`.

## 3. Repository structure

``` text
faralpha-kubernetes-assignment/
├── app.py
├── requirements.txt
├── Dockerfile
├── .dockerignore
├── README.md
├── kubernetes/
│   ├── mongodb-secret.yaml.example
│   ├── mongodb-pv-pvc.yaml
│   ├── mongodb-statefulset.yaml
│   ├── mongodb-service.yaml
│   ├── flask-deployment.yaml
│   ├── flask-service.yaml
│   └── flask-hpa.yaml
```

## 4. Prerequisites

-   Windows 11 (or another supported operating system)
-   Docker Desktop
-   Python 3.8+
-   `pip`
-   Minikube
-   `kubectl`
-   A Docker Hub account (or another container registry)

Check installations:

``` powershell
docker --version
python --version
kubectl version --client
minikube version
```

## 5. Build and publish the Flask image

From the project root, build the image:

``` powershell
docker build -t sahil7250/flask-mongodb-app:v1 .
```

Log in and push:

``` powershell
docker login
docker push sahil7250/flask-mongodb-app:v1
```

**Deployment image:** `sahil7250/flask-mongodb-app:v1`\
**Docker image pull policy:** `Always` (pull from Docker Hub during pod startup)\
**Docker Hub repository:** <https://hub.docker.com/r/sahil7250/flask-mongodb-app>
**Current image digest:** `sha256:f4d6b9d076de032ceda225384f91f5e3f5418ba4a5333ae6037138b27cead571`

The image runs Gunicorn as an unprivileged user with two workers and four
threads per worker. Build and push the image again whenever `app.py`,
`requirements.txt`, or the Dockerfile changes.

## 6. Start Minikube

``` powershell
minikube start --driver=docker
minikube addons enable metrics-server
kubectl get nodes
kubectl get pods -A
```

## 7. Configure MongoDB credentials

Create a Kubernetes Secret locally. Do not commit real passwords or
credentials to GitHub.

Example command (replace the example password with your own strong
password):

``` powershell
kubectl create secret generic mongodb-secret `
  --from-literal=MONGO_INITDB_ROOT_USERNAME=faralpha `
  --from-literal=MONGO_INITDB_ROOT_PASSWORD=<YOUR_PASSWORD>
```

The repository should contain only a safe example/template file, not the
live Secret containing your password.

## 8. Deploy MongoDB storage and database

Apply the storage resources:

``` powershell
kubectl apply -f kubernetes/mongodb-pv-pvc.yaml
kubectl get pv
kubectl get pvc
```

Apply MongoDB Service and StatefulSet:

``` powershell
kubectl apply -f kubernetes/mongodb-service.yaml
kubectl apply -f kubernetes/mongodb-statefulset.yaml
kubectl rollout status statefulset/mongodb
```

Verify:

``` powershell
kubectl get pods
kubectl get services
kubectl get pvc
kubectl logs mongodb-0
```

Expected checks (confirm with your own output): - MongoDB pod reaches
`Running` and `1/1 Ready`. - MongoDB PVC reaches `Bound`. - MongoDB
Service is `ClusterIP`.

## 9. Deploy Flask

Apply:

``` powershell
kubectl apply -f kubernetes/flask-deployment.yaml
kubectl apply -f kubernetes/flask-service.yaml
kubectl rollout status deployment/flask-app
kubectl get pods
kubectl get services
```

The Flask Deployment should have at least 2 replicas.

Kubernetes uses `/health/live` for startup and liveness checks. Readiness
uses `/health/ready`, which returns ready only after MongoDB answers a ping.
The liveness endpoint stays independent of MongoDB, so a database outage does
not make Kubernetes restart healthy Flask processes.

Access the app locally:

``` powershell
kubectl port-forward svc/flask-service 5000:5000
```

Open <http://localhost:5000/>.

## 10. Test the API and MongoDB connection

Keep the port-forward terminal running. Run the following in a **PowerShell**
terminal (not Command Prompt). `Invoke-RestMethod` is a PowerShell command;
screenshots showing it entered at a `C:\...>` Command Prompt prove only that
the command was unavailable there, not that the API call succeeded or failed.

Check the root endpoint:

``` powershell
Invoke-RestMethod -Method Get -Uri http://localhost:5000/
```

Insert a document:

``` powershell
$inserted = Invoke-RestMethod -Method Post `
  -Uri http://localhost:5000/data `
  -ContentType "application/json" `
  -Body '{"sampleKey":"sampleValue"}'
$inserted
$id = $inserted.id
```

Expected response (HTTP 201; the returned ID can be used for single-record
read and delete requests):

``` json
{"id":"65f...","status":"Data inserted"}
```

Retrieve the stored document and confirm it contains the inserted value:

``` powershell
$page = Invoke-RestMethod -Method Get -Uri "http://localhost:5000/data?limit=25&offset=0"
$page | ConvertTo-Json -Depth 5
```

The response is a page object; `items` includes the inserted document and its
`id`, while `limit`, `offset`, and `total` describe the page:

``` json
{"items":[{"id":"65f...","sampleKey":"sampleValue"}],"limit":25,"offset":0,"total":1}
```

Read one document by its returned ID:

``` powershell
Invoke-RestMethod -Method Get -Uri "http://localhost:5000/data/$id"
```

Delete one document by ID:

``` powershell
Invoke-RestMethod -Method Delete -Uri "http://localhost:5000/data/$id"
```

The API rejects non-object JSON, invalid pagination, and payloads over 1 MB
with client errors. Database failures return HTTP 503 without returning
connection details to the caller.

Check liveness and database readiness directly:

``` powershell
Invoke-RestMethod -Method Get -Uri http://localhost:5000/health/live
Invoke-RestMethod -Method Get -Uri http://localhost:5000/health/ready
```

## 11. Verify MongoDB persistence

1. Insert a uniquely identifiable document using the successful `POST /data`
   command above (for example, include a timestamp in a `persistenceId` field).
2. Confirm that exact document appears in `GET /data` and record the output.
3. Delete the MongoDB pod:

``` powershell
kubectl delete pod mongodb-0
```

4. Wait for the StatefulSet to recreate it:

``` powershell
kubectl rollout status statefulset/mongodb
kubectl get pods
```

5. Call `GET /data` again and confirm the same `persistenceId` is still
   present. Record this second output.

Deleting and recreating the pod alone does not verify persistence. Mark this
test successful only when the record is shown before and after the restart.

## 12. Horizontal Pod Autoscaler (HPA)

The HPA configuration should target: - CPU average utilization:
**70%** - Minimum Flask replicas: **2** - Maximum Flask replicas: **5**

Check HPA and metrics:

``` powershell
kubectl get hpa
kubectl top pods
kubectl describe hpa flask-hpa
```

For autoscaling evidence: 1. Confirm the metrics API is available. 2.
Generate sustained CPU load against the Flask application using a load
generator. 3. Watch HPA and pod counts in separate terminals:

``` powershell
kubectl get hpa -w
```

``` powershell
kubectl get pods -w
```

4.  Record the observed CPU utilization and replica count.
5.  Stop the load generator.
6.  Continue monitoring until the Deployment scales back toward its
    minimum of 2 replicas.

Do not assume that a load command caused scaling. If the CPU does not
exceed the target or replicas do not increase, investigate and repeat
with an appropriate sustained load.

### Autoscaling evidence status (2026-12-10)

The supplied terminal captures show Flask pods increasing from 2 to 4, HPA
events recording successful resizes to 3 and 4 because CPU utilization was
above target, Deployment events scaling the ReplicaSet back from 4 to 2, and
a final HPA state of 2 replicas. The HPA description capture reports a later
sample of `65% (131m) / 70%`; it does not show a live `kubectl get hpa -w`
sample above 70% at the moment replicas increased. Therefore the screenshots
support that scale-up and scale-down events occurred, but do not satisfy the
requested live-watch evidence of CPU above 70% while replicas rise. Do not
report a peak of 166% or 5 replicas from the replacement screenshots.

The supplied screenshot crops do not show the system clock. Recapture them
with the clock visible if the reviewer requires that detail.

| Test phase | Evidence in supplied captures | Result |
|---|---|---|
| Scale-up | Pod watch shows new pods; HPA events record scale-up to 3 and 4 above target | Scale-up events visible; live CPU-above-70 watch still needed |
| Scale-down | Deployment events show scale-down from 4 to 2; final HPA shows 2 replicas | Scale-down visible; recapture with clock if required |

The load used for the recorded run was generated inside the cluster. After
deploying the application, run four BusyBox generators, then watch
`kubectl get hpa -w` and `kubectl get pods -w` in separate terminals:

``` powershell
1..4 | ForEach-Object {
  $name = "hpa-load-$_"
  kubectl run $name --image=busybox:1.36 --restart=Never -- sh -c "while true; do for i in 1 2 3 4 5 6 7 8; do wget -q -O /dev/null http://flask-service:5000/ & done; wait; done"
}
kubectl get hpa flask-hpa -w
kubectl describe hpa flask-hpa
kubectl top pods
```

Stop the load with `kubectl delete pod hpa-load-1 hpa-load-2 hpa-load-3 hpa-load-4`,
then continue monitoring until the HPA returns to 2 replicas. HPA scale-down
has a stabilization window, so it may take several minutes. Confirm the result with
`kubectl get hpa flask-hpa` and `kubectl get deployment flask-app`; a load
command alone is not proof that scaling occurred.

## 13. DNS resolution inside Kubernetes

Kubernetes provides cluster DNS so that Pods can find Services using DNS
names rather than relying on changing Pod IP addresses.

In this project, the MongoDB Service is named `mongodb`. Flask uses the
service name in its connection URI:

``` text
mongodb://<username>:<password>@mongodb:27017/flask_db?authSource=admin
```

The name `mongodb` resolves to the ClusterIP of the MongoDB Service
through Kubernetes DNS. The Service then forwards traffic to the MongoDB
Pod selected by its labels. This gives Flask a stable endpoint even if
the MongoDB Pod is recreated and receives a different Pod IP.

The MongoDB Service is `ClusterIP`, so it is reachable inside the
cluster and is not directly exposed as a public external service.

## 14. Resource requests and limits

The assignment asks for sample requests of 0.2 CPU and 250M memory, and
limits of 0.5 CPU and 500M memory, for both Flask and MongoDB.

| Resource | Flask/MongoDB request | Flask/MongoDB limit |
|---|---|---|
| CPU | `200m` (0.2 CPU) | `500m` (0.5 CPU) |
| Memory | `250Mi` | `500Mi` |

**Requests** are the resources Kubernetes uses when scheduling a Pod.
They represent the amount of CPU and memory the container requests.

**Limits** set the maximum resources the container can use. CPU is
throttled when its limit is reached; a container that exceeds its memory
limit may be terminated with an out-of-memory (OOM) condition.

Confirm the actual resource settings in both workload YAML files.
Capture actual usage with:

``` powershell
kubectl top pods
```

## 15. Design choices

Complete or revise these notes to match the resources actually deployed:

-   **Flask Deployment:** Deployments manage stateless Flask replicas
    and support rolling updates.
-   **MongoDB StatefulSet:** StatefulSet is suitable for a stateful
    database workload that needs stable Pod identity and persistent
    storage.
-   **ClusterIP for MongoDB:** Keeps the database reachable inside the
    cluster without directly exposing it outside.
-   **Flask Service:** Provides a stable in-cluster endpoint for Flask
    Pods. Local access is provided with `kubectl port-forward`.
-   **PV and PVC:** Separate the storage resource from the database Pod
    lifecycle so data can persist across Pod recreation.
-   **Secret:** Keeps database credentials out of the application source
    code and passes them to the workload at runtime.
-   **HPA:** Adjusts the number of Flask replicas based on observed CPU
    utilization, within the configured minimum and maximum.
-   **Request validation:** Rejects malformed, non-object, or oversized JSON
    before it reaches MongoDB.
-   **Pagination and IDs:** Gives clients a stable page size and document IDs
    so they can fetch or delete one record without loading the whole collection.
-   **Health probes:** Liveness checks Flask alone; readiness checks MongoDB
    with a ping so Kubernetes only routes traffic to a ready replica.
-   **Non-root container:** Gunicorn runs as an unprivileged `app` user.

**Alternatives considered:**  
- A regular Deployment was not used for MongoDB because a StatefulSet provides stable Pod identity and is better suited to a stateful database.  
- A `LoadBalancer` Service was not used for MongoDB because database access should remain inside the cluster; `ClusterIP` prevents direct external exposure.  
- A NodePort was not used for Flask because `kubectl port-forward` provides temporary local access without changing the cluster networking.  
- MongoDB host storage was used through a manually bound PV in this local Minikube deployment. A dynamic StorageClass would be preferable in a managed cluster.

## 16. Testing summary and issues encountered

| Test | Evidence / command | Actual result |
|---|---|---|
| Flask root endpoint | Browser at `http://localhost:5000/` | Passed; screenshot shows welcome message and timestamp. |
| Insert document | PowerShell `POST /data` through port-forward | Not evidenced by the replacement screenshot; capture the POST response and returned ID. |
| Retrieve document | PowerShell `GET /data/<id>` | Supplied screenshot shows a successful GET with the document fields. |
| MongoDB authentication | Flask-to-MongoDB request | Passed; successful insert and read used the authenticated connection. |
| MongoDB persistence | Delete `mongodb-0`, compare a record before and after | Not evidenced by the replacement screenshot; capture the same record before and after pod recreation. |
| Validation | Invalid JSON, oversized limit, and invalid ID requests | Passed; returned HTTP 400. |
| Per-document operations | GET and DELETE by ID | Passed; GET returned the record, DELETE returned `Data deleted`, and a later GET returned 404. |
| Health checks | `/health/live` and `/health/ready` | Passed; liveness returned `alive` and MongoDB readiness returned `ready`. |
| Container user | `kubectl exec deployment/flask-app -- id` | Passed; process runs as unprivileged `uid=999(app)`. |
| HPA metrics | `kubectl get hpa`; `kubectl top pods` | HPA target is 70%; supplied scale-up event reports CPU above target, but no live sample above 70% is included. |
| HPA scale-up | HPA events and `kubectl get pods -w` | Supplied captures show scale-up from 2 to 4 and HPA successful-rescale events; live HPA watch above 70% remains to be captured. |
| HPA scale-down | Deployment events and final `kubectl get hpa` | Supplied captures show scale-down from 4 to 2 and final 2 replicas. |
| Resource metrics | `kubectl top nodes` and `kubectl top pods` | Passed; screenshots and live `kubectl top pods` returned resource metrics. |

Evidence screenshots:

- [Docker Hub image rollout](Screenshots/dockerhub-image-rollout.png)
- [API GET record](Screenshots/api-get-record.png)
- [Flask pod watch during scale-up](Screenshots/hpa-scale-up-watch.png)
- [HPA scale-up events](Screenshots/hpa-rescale-events.png)
- [Deployment scale-up and scale-down events](Screenshots/deployment-rescale-events.png)
- [HPA final state after load stopped](Screenshots/hpa-scale-down-final.png)

**Issues encountered and resolutions:**
- **Issue:** HPA initially showed `<unknown>` CPU utilization.
- **Cause:** Metrics-server was not configured and could not verify the Minikube kubelet TLS certificate.
- **Resolution:** The screenshots later show metrics-server installed and numeric HPA metrics available. Record the exact configuration used from the cluster before documenting a specific flag; the screenshots alone do not establish it.
- **Issue:** The Deployment previously used a local-only image.
- **Resolution:** Updated the Deployment to use `sahil7250/flask-mongodb-app:v1` with `imagePullPolicy: Always` and rolled it out from Docker Hub.

## 17. Cleanup

When finished testing, resources can be removed with:

``` powershell
kubectl delete -f kubernetes/flask-hpa.yaml
kubectl delete -f kubernetes/flask-service.yaml
kubectl delete -f kubernetes/flask-deployment.yaml
kubectl delete -f kubernetes/mongodb-service.yaml
kubectl delete -f kubernetes/mongodb-statefulset.yaml
kubectl delete -f kubernetes/mongodb-pv-pvc.yaml
kubectl delete secret mongodb-secret
```

Only run cleanup after testing is complete and you no longer need the
cluster.
