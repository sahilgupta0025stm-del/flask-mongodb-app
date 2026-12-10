# FarAlpha Intern Assignment -- Flask + MongoDB on Kubernetes

> **Status:** Deployment and core API tests completed.

## 1. Project overview

This project deploys a Python Flask application connected to MongoDB on
a local Kubernetes cluster using Minikube.

The Flask application provides: - `GET /` -- returns a welcome message
with the current date and time. - `POST /data` -- inserts a JSON
document into MongoDB. - `GET /data` -- retrieves documents stored in
MongoDB.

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

**Current local image reference:** `flask-mongodb-app:local`\
**Docker image pull policy:** `Never` (local Minikube testing)\
**Registry image and repository URL:** To be added after the image is pushed.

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

Before applying, update the image in `kubernetes/flask-deployment.yaml`
to your actual registry image.

Apply:

``` powershell
kubectl apply -f kubernetes/flask-deployment.yaml
kubectl apply -f kubernetes/flask-service.yaml
kubectl rollout status deployment/flask-app
kubectl get pods
kubectl get services
```

The Flask Deployment should have at least 2 replicas.

Access the app locally:

``` powershell
kubectl port-forward svc/flask-service 5000:5000
```

Open <http://localhost:5000/>.

## 10. Test the API and MongoDB connection

Keep the port-forward terminal running. In a second PowerShell window,
send a POST request:

``` powershell
Invoke-RestMethod -Method Post `
  -Uri http://localhost:5000/data `
  -ContentType "application/json" `
  -Body '{"sampleKey":"sampleValue"}'
```

Expected response:

``` json
{"status":"Data inserted"}
```

Retrieve the stored document:

``` powershell
Invoke-RestMethod -Method Get -Uri http://localhost:5000/data
```

Confirm the response includes the document inserted above.

## 11. Verify MongoDB persistence

1.  Insert a test document using `POST /data`.
2.  Confirm it appears using `GET /data`.
3.  Delete the MongoDB pod:

``` powershell
kubectl delete pod mongodb-0
```

4.  Wait for the StatefulSet to recreate it:

``` powershell
kubectl rollout status statefulset/mongodb
kubectl get pods
```

5.  Call `GET /data` again and confirm the original document is still
    present.

Only mark this test successful if the same record is returned after the
pod restart.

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

### Actual autoscaling results

| Test phase | Observed CPU utilization | Current replicas | Desired replicas | Result |
|---|---:|---:|---:|---|
| Before load | 0% / 70% target | 2 | 2 | Metrics available; no scale-up needed |
| During sustained load | Not measured yet | 2 | 2 | Pending load test |
| After load stopped | Not measured yet | 2 | 2 | Pending scale-down test |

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

**Alternatives considered:**  
- A regular Deployment was not used for MongoDB because a StatefulSet provides stable Pod identity and is better suited to a stateful database.  
- A `LoadBalancer` Service was not used for MongoDB because database access should remain inside the cluster; `ClusterIP` prevents direct external exposure.  
- A NodePort was not used for Flask because `kubectl port-forward` provides temporary local access without changing the cluster networking.  
- MongoDB host storage was used through a manually bound PV in this local Minikube deployment. A dynamic StorageClass would be preferable in a managed cluster.

## 16. Testing summary and issues encountered

| Test | Evidence / command | Actual result |
|---|---|---|
| Flask root endpoint | `GET /` | Passed; returned the welcome message and current time |
| Insert document | `POST /data` | Passed; returned `{"status":"Data inserted"}` |
| Retrieve documents | `GET /data` | Passed; returned the inserted documents |
| MongoDB authentication | Flask-to-MongoDB connection | Passed; Flask connected through the Kubernetes Secret credentials |
| MongoDB persistence | Delete `mongodb-0` and retrieve data | Passed; document count remained 2 after pod recreation |
| HPA metrics | `kubectl top pods` | Passed; metrics showed Flask pods at `1m CPU` and `32Mi memory` |
| HPA scale-up | Sustained CPU load | Not completed |
| HPA scale-down | Stop load and monitor replicas | Not completed |
| Resource metrics | `kubectl top nodes` and `kubectl top pods` | Passed |

**Issues encountered and resolutions:**
- **Issue:** HPA initially showed `<unknown>` CPU utilization.
- **Cause:** Metrics-server was not configured and could not verify the Minikube kubelet TLS certificate.
- **Resolution:** Installed metrics-server and configured `--kubelet-insecure-tls`; `kubectl top pods` and HPA CPU metrics then became available.
- **Issue:** The initial local image could not be pulled.
- **Cause:** The Deployment referenced a placeholder or remote image and did not use the local Minikube image.
- **Resolution:** Built `flask-mongodb-app:local`, imported it into the Minikube node, set `imagePullPolicy: Never`, and completed the rollout.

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