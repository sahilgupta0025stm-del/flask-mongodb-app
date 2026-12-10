# FarAlpha Intern Assignment -- Flask + MongoDB on Kubernetes

> **Status:** Deployment uses the published Docker Hub image. API, persistence, and HPA results are recorded with new terminal screenshots in `Screenshots/`.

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

**Deployment image:** `sahil7250/flask-mongodb-app:v1`\
**Docker image pull policy:** `Always` (pull from Docker Hub during pod startup)\
**Docker Hub repository:** <https://hub.docker.com/r/sahil7250/flask-mongodb-app>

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
Invoke-RestMethod -Method Post `
  -Uri http://localhost:5000/data `
  -ContentType "application/json" `
  -Body '{"sampleKey":"sampleValue"}'
```

Expected response (HTTP 201):

``` json
{"status":"Data inserted"}
```

Retrieve the stored document and confirm it contains the inserted value:

``` powershell
Invoke-RestMethod -Method Get -Uri http://localhost:5000/data
```

The expected list includes `{"sampleKey":"sampleValue"}`. Save the actual
command output or a screenshot from PowerShell as evidence. A browser response
from `/` does not verify either `/data` operation.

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

### Autoscaling results (live Minikube run, 2026-12-10)

Four in-cluster request generators sent concurrent requests to the Flask
Service. The live HPA watch showed `102%/70%` (205m against a 200m CPU
request) while replicas increased from 2 to 3; the HPA event log records a
further increase to 4. After the generators were stopped and the scale-down
stabilization window elapsed, the HPA returned to 2 replicas at `0%/70%`.
The screenshots in `Screenshots/` show these outputs with the system clock.

| Test phase | Observed CPU utilization | Current replicas | Desired replicas | Result |
|---|---:|---:|---:|---|
| Before load | 0% / 70% target | 2 | 2 | Metrics available; baseline |
| During sustained load | 102% / 70% target (205m / 200m request) | 2 to 3, then 4 | 3, then 4 | Above target; scale-up recorded |
| After load stopped | 0% / 70% target | 2 | 2 | All 2 replicas ready |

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

**Alternatives considered:**  
- A regular Deployment was not used for MongoDB because a StatefulSet provides stable Pod identity and is better suited to a stateful database.  
- A `LoadBalancer` Service was not used for MongoDB because database access should remain inside the cluster; `ClusterIP` prevents direct external exposure.  
- A NodePort was not used for Flask because `kubectl port-forward` provides temporary local access without changing the cluster networking.  
- MongoDB host storage was used through a manually bound PV in this local Minikube deployment. A dynamic StorageClass would be preferable in a managed cluster.

## 16. Testing summary and issues encountered

| Test | Evidence / command | Actual result |
|---|---|---|
| Flask root endpoint | Browser at `http://localhost:5000/` | Passed; screenshot shows welcome message and timestamp. |
| Insert document | PowerShell `POST /data` through port-forward | Passed; returned `Data inserted` (HTTP 201). |
| Retrieve documents | PowerShell `GET /data` through port-forward | Passed; returned the posted document. |
| MongoDB authentication | Flask-to-MongoDB request | Passed; successful insert and read used the authenticated connection. |
| MongoDB persistence | Delete `mongodb-0`, compare a record before and after | Passed; `review-evidence-2026-12-10-1022` appeared before and after pod recreation. |
| HPA metrics | `kubectl get hpa`; `kubectl top pods` | Passed; observed `102%/70%` (205m/200m request) under load. |
| HPA scale-up | Four BusyBox request generators and `kubectl get hpa -w` | Passed; watch showed replicas increase from 2 to 3 above target; HPA events recorded scaling to 4. |
| HPA scale-down | Stop all generators and monitor replicas | Passed; HPA events recorded scaling down to 2; final Deployment was 2/2 ready at `0%/70%`. |
| Resource metrics | `kubectl top nodes` and `kubectl top pods` | Passed; screenshots and live `kubectl top pods` returned resource metrics. |

Evidence screenshots:

- [Docker Hub image rollout](Screenshots/dockerhub-image-rollout.png)
- [API and MongoDB persistence](Screenshots/api-and-mongodb-persistence.png)
- [HPA live scale-up watch](Screenshots/hpa-scale-up-watch.png)
- [HPA scale-up and scale-down events](Screenshots/hpa-rescale-events.png)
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
