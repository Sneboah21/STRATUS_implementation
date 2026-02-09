#!/bin/bash
# create_solvable_failures.sh

echo "Creating 6 auto-solvable failure scenarios..."

# Scenario 1: Wrong Image Tag
kubectl create deployment nginx-wrong-tag --image=nginx:nonexistent-tag --replicas=2

# Scenario 2: Memory Limit Too Low
kubectl create deployment memory-crash --image=nginx:latest --replicas=1
kubectl set resources deployment/memory-crash --limits=memory=10Mi

# Scenario 3: Typo in Command
kubectl create deployment typo-command --image=busybox --replicas=1 -- /bin/sh -c "eco Hello"

# Scenario 4: Missing ConfigMap
cat <<EOF | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: app-needs-config
spec:
  replicas: 1
  selector:
    matchLabels:
      app: configapp
  template:
    metadata:
      labels:
        app: configapp
    spec:
      containers:
      - name: nginx
        image: nginx:latest
        envFrom:
        - configMapRef:
            name: missing-config
EOF

# Scenario 5: Too Many Replicas
kubectl create deployment too-many-replicas --image=nginx:latest --replicas=100

# Scenario 6: Wrong Health Check Port
cat <<EOF | kubectl apply -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: bad-healthcheck
spec:
  replicas: 1
  selector:
    matchLabels:
      app: healthapp
  template:
    metadata:
      labels:
        app: healthapp
    spec:
      containers:
      - name: nginx
        image: nginx:latest
        ports:
        - containerPort: 80
        livenessProbe:
          httpGet:
            path: /
            port: 8080
          initialDelaySeconds: 5
          periodSeconds: 5
EOF

echo ""
echo "✅ Created 6 solvable failure scenarios!"
echo "⏳ Waiting 30 seconds for failures to manifest..."
sleep 30
echo ""
echo "🚀 Now run: python stratus_orchestrator.py"
