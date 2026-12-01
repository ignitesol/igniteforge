---
name: "devops-docker-containerization"
description: "Help containerize applications by creating optimized, production-ready Dockerfiles with multi-stage builds, security best practices, and layer caching. Trigger when the user needs a Dockerfile, wants to containerize an app, or asks about Docker best practices."
---

# Docker Containerization Skill

This skill helps AI assistants containerize backend and frontend applications by
creating portable, production-ready Dockerfiles.

## Context

Use these templates as a starting point and adapt them to the application's
runtime, deployment platform, and container registry.

## Key Principles

1. **Multi-stage builds** for smaller final images
2. **Layer caching optimization** for faster builds
3. **Security best practices** (non-root user, minimal base images)
4. **Production-ready** configurations

## Identifying Application Type

Before suggesting a Dockerfile, identify:

1. **Primary language/runtime**: Node.js, Python, Java, Go, .NET, etc.
2. **Application type**: Backend API, Frontend SPA, Full-stack, Static site
3. **Build requirements**: Does it need compilation/bundling?
4. **Runtime dependencies**: What's needed to run the app?

Ask these questions if not clear from the codebase:
- "What language/framework is your application using?"
- "Is this a backend API or frontend application?"
- "Does your app require a build step?"
- "What port does your application run on?"

---

## Backend Application Templates

### Node.js / Express / NestJS / Fastify

```dockerfile
# Multi-stage build for Node.js backend
FROM node:20-alpine AS builder

WORKDIR /app

# Copy package files
COPY package*.json ./

# Install dependencies (including dev dependencies for build)
RUN npm ci

# Copy source code
COPY . .

# Build the application (if TypeScript or needs bundling)
RUN npm run build

# Production stage
FROM node:20-alpine

WORKDIR /app

# Create non-root user
RUN addgroup -g 1001 -S nodejs && \
    adduser -S nodejs -u 1001

# Copy package files
COPY package*.json ./

# Install only production dependencies
RUN npm ci --only=production && \
    npm cache clean --force

# Copy built application from builder
COPY --from=builder --chown=nodejs:nodejs /app/dist ./dist
# OR for non-compiled apps:
# COPY --from=builder --chown=nodejs:nodejs /app/src ./src

# Copy any other necessary files (config, etc.)
COPY --chown=nodejs:nodejs . .

# Switch to non-root user
USER nodejs

# Expose port (update based on app)
EXPOSE 3000

# Health check (optional but recommended)
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD node -e "require('http').get('http://localhost:3000/health', (r) => {process.exit(r.statusCode === 200 ? 0 : 1)})"

# Start the application
CMD ["node", "dist/main.js"]
# OR for non-compiled:
# CMD ["node", "src/index.js"]
```

**Customization points:**
- Port: Update `EXPOSE` and health check port
- Start command: Update `CMD` based on entry point
- Build output: Adjust `dist` path if different
- Health check endpoint: Update `/health` to actual endpoint

### Python / FastAPI / Django / Flask

```dockerfile
# Multi-stage build for Python backend
FROM python:3.11-slim AS builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc && \
    rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .

# Install Python dependencies
RUN pip install --user --no-cache-dir -r requirements.txt

# Production stage
FROM python:3.11-slim

WORKDIR /app

# Create non-root user
RUN useradd -m -u 1001 appuser

# Copy Python dependencies from builder
COPY --from=builder /root/.local /home/appuser/.local

# Copy application code
COPY --chown=appuser:appuser . .

# Update PATH
ENV PATH=/home/appuser/.local/bin:$PATH

# Switch to non-root user
USER appuser

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health').read()"

# Start application
# For FastAPI/Uvicorn:
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
# For Django:
# CMD ["gunicorn", "myproject.wsgi:application", "--bind", "0.0.0.0:8000"]
# For Flask:
# CMD ["gunicorn", "app:app", "--bind", "0.0.0.0:8000"]
```

**Customization points:**
- Python version: Update `3.11` to required version
- System dependencies: Add to `apt-get install` if needed
- Port: Update based on application
- Start command: Choose appropriate server (uvicorn, gunicorn, etc.)

### Go / Gin / Echo / Fiber

```dockerfile
# Multi-stage build for Go backend
FROM golang:1.21-alpine AS builder

WORKDIR /app

# Copy go mod files
COPY go.mod go.sum ./

# Download dependencies
RUN go mod download

# Copy source code
COPY . .

# Build the application
RUN CGO_ENABLED=0 GOOS=linux go build -a -installsuffix cgo -o main .

# Production stage - minimal scratch image
FROM alpine:latest

WORKDIR /app

# Install ca-certificates for HTTPS calls
RUN apk --no-cache add ca-certificates

# Create non-root user
RUN addgroup -g 1001 -S appuser && \
    adduser -S appuser -u 1001

# Copy binary from builder
COPY --from=builder --chown=appuser:appuser /app/main .

# Copy config files if needed
# COPY --chown=appuser:appuser config/ ./config/

# Switch to non-root user
USER appuser

# Expose port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost:8080/health || exit 1

# Run the application
CMD ["./main"]
```

**Customization points:**
- Go version: Update `1.21` to required version
- Build flags: Adjust for specific needs
- Port: Update based on application
- Binary name: Change `main` if different

### Java / Spring Boot

```dockerfile
# Multi-stage build for Java/Spring Boot
FROM eclipse-temurin:17-jdk-alpine AS builder

WORKDIR /app

# Copy Maven/Gradle files
# For Maven:
COPY pom.xml .
COPY mvnw .
COPY .mvn .mvn
# For Gradle:
# COPY build.gradle settings.gradle gradlew ./
# COPY gradle gradle

# Download dependencies (cached layer)
RUN ./mvnw dependency:go-offline
# For Gradle: RUN ./gradlew build --no-daemon || return 0

# Copy source code
COPY src src

# Build the application
RUN ./mvnw package -DskipTests
# For Gradle: RUN ./gradlew build --no-daemon

# Production stage
FROM eclipse-temurin:17-jre-alpine

WORKDIR /app

# Create non-root user
RUN addgroup -g 1001 -S spring && \
    adduser -S spring -u 1001

# Copy JAR from builder
COPY --from=builder --chown=spring:spring /app/target/*.jar app.jar

# Switch to non-root user
USER spring

# Expose port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=40s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost:8080/actuator/health || exit 1

# Run the application
ENTRYPOINT ["java", "-jar", "app.jar"]
```

**Customization points:**
- Java version: Update `17` to required version
- Build tool: Choose Maven or Gradle
- JAR location: Adjust path if different
- Port: Update based on application

---

## Frontend Application Templates

### React / Vue / Angular (Static Build)

```dockerfile
# Multi-stage build for frontend SPA
FROM node:20-alpine AS builder

WORKDIR /app

# Copy package files
COPY package*.json ./

# Install dependencies
RUN npm ci

# Copy source code
COPY . .

# Build the application (creates optimized production build)
RUN npm run build

# Production stage - serve with nginx
FROM nginx:1.25-alpine

# Copy built files to nginx
COPY --from=builder /app/dist /usr/share/nginx/html
# For React (create-react-app): /app/build
# For Vue: /app/dist
# For Angular: /app/dist/your-app-name

# Copy custom nginx configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Expose port
EXPOSE 80

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost/health || exit 1

# Start nginx
CMD ["nginx", "-g", "daemon off;"]
```

**Required: nginx.conf**

Create `nginx.conf` in your project root:

```nginx
server {
    listen 80;
    server_name _;
    root /usr/share/nginx/html;
    index index.html;

    # Gzip compression
    gzip on;
    gzip_vary on;
    gzip_min_length 1024;
    gzip_types text/plain text/css text/xml text/javascript application/x-javascript application/xml+rss application/javascript application/json;

    # Security headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;

    # Health check endpoint
    location /health {
        access_log off;
        return 200 "healthy\n";
        add_header Content-Type text/plain;
    }

    # SPA routing - serve index.html for all routes
    location / {
        try_files $uri $uri/ /index.html;
    }

    # Cache static assets
    location ~* \.(jpg|jpeg|png|gif|ico|css|js|svg|woff|woff2|ttf|eot)$ {
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

**Customization points:**
- Build output directory: Update based on framework
- Port: Frontend typically uses 80 (proxied by Caddy)
- nginx config: Adjust caching, security headers as needed

### Next.js (Server-Side Rendering)

```dockerfile
# Multi-stage build for Next.js
FROM node:20-alpine AS builder

WORKDIR /app

# Copy package files
COPY package*.json ./

# Install dependencies
RUN npm ci

# Copy source code
COPY . .

# Build Next.js app
RUN npm run build

# Production stage
FROM node:20-alpine

WORKDIR /app

# Create non-root user
RUN addgroup -g 1001 -S nodejs && \
    adduser -S nextjs -u 1001

# Copy package files
COPY package*.json ./

# Install only production dependencies
RUN npm ci --only=production && \
    npm cache clean --force

# Copy built Next.js files
COPY --from=builder --chown=nextjs:nodejs /app/.next ./.next
COPY --from=builder --chown=nextjs:nodejs /app/public ./public
COPY --from=builder --chown=nextjs:nodejs /app/next.config.js ./

# Switch to non-root user
USER nextjs

# Expose port
EXPOSE 3000

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD node -e "require('http').get('http://localhost:3000/api/health', (r) => {process.exit(r.statusCode === 200 ? 0 : 1)})"

# Start Next.js
CMD ["npm", "start"]
```

**Customization points:**
- Node version: Update based on requirements
- Port: Next.js defaults to 3000
- Health check: Create `/api/health` endpoint

---

## Common Patterns and Best Practices

### Environment Variables

Applications should read configuration from environment variables:

**Node.js example:**
```javascript
const port = process.env.PORT || 3000;
const dbUrl = process.env.DATABASE_URL;
```

**Python example:**
```python
import os
port = int(os.getenv('PORT', 8000))
db_url = os.getenv('DATABASE_URL')
```

**In Dockerfile:**
```dockerfile
# Set default environment variables
ENV NODE_ENV=production \
    PORT=3000

# App will override these with values from docker-compose
```

### Multi-Architecture Support

For ARM64 and AMD64 support:

```dockerfile
# Use multi-arch base images
FROM --platform=$BUILDPLATFORM node:20-alpine AS builder

# Build for target platform
ARG TARGETPLATFORM
ARG BUILDPLATFORM

# Rest of Dockerfile...
```

### Database Migrations

For backends with database migrations:

**Option 1: Separate init container (recommended)**
Create `docker-compose.yml` includes:
```yaml
services:
  app-migrate:
    image: your-app-image
    command: npm run migrate
    restart: "no"
  
  app:
    image: your-app-image
    depends_on:
      app-migrate:
        condition: service_completed_successfully
```

**Option 2: In Dockerfile entrypoint**
Create `entrypoint.sh`:
```bash
#!/bin/sh
# Run migrations
npm run migrate

# Start application
exec "$@"
```

Then in Dockerfile:
```dockerfile
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
CMD ["node", "dist/main.js"]
```

### Handling Secrets

**Never** build secrets into Docker images:

```dockerfile
# ❌ WRONG - secrets in image
ENV DATABASE_PASSWORD=secret123

# Dockerfile ENV is evaluated while building the image; omit secret values here.
```

Inject secrets when the container starts, for example:

```bash
# Load environment variables from a private file at runtime, outside the image build.
docker run --env-file /path/to/runtime.env myapp:latest
```

Secrets can come from:
1. A private environment file passed with `--env-file`; mounting a file alone does not populate environment variables.
2. Deployment-platform secret injection, with GitHub Secrets used by the deployment workflow rather than passed as image build arguments.
3. AWS Secrets Manager or the runtime platform's secret store for production.

### .dockerignore File

Always create `.dockerignore` to reduce build context:

```
# Dependencies
node_modules/
__pycache__/
*.pyc
vendor/
target/

# Version control
.git/
.gitignore
.github/

# IDE
.vscode/
.idea/
*.swp
*.swo

# OS
.DS_Store
Thumbs.db

# Build artifacts
dist/
build/
*.log

# Tests
coverage/
*.test.js
__tests__/

# Environment files
.env
.env.local
.env.*.local

# Documentation
README.md
docs/
```

---

## Optimization Strategies

### Layer Caching

Order Dockerfile commands from least to most frequently changing:

```dockerfile
# 1. Base image (rarely changes)
FROM node:20-alpine

# 2. System packages (rarely changes)
RUN apk add --no-cache curl

# 3. Dependencies (changes occasionally)
COPY package*.json ./
RUN npm ci

# 4. Application code (changes frequently)
COPY . .
```

### Reducing Image Size

1. **Use Alpine images**: `node:20-alpine` vs `node:20` (100MB+ difference)
2. **Multi-stage builds**: Don't include build tools in final image
3. **Clean up in same layer**:
   ```dockerfile
   RUN apt-get update && \
       apt-get install -y pkg && \
       rm -rf /var/lib/apt/lists/*
   ```
4. **Production dependencies only**: `npm ci --only=production`

### Security Hardening

1. **Non-root user**: Always run as non-root
2. **Scan for vulnerabilities**: Use `docker scan` or Trivy
3. **Minimal base images**: Alpine, distroless, or scratch
4. **Update regularly**: Keep base images and dependencies current

---

## Integration with Container Build Workflows

Keep the Dockerfile compatible with standard local and CI container builds.

### Requirements

1. **Dockerfile location**: Keep it at the repository root or configure the
   build workflow with its actual location.
2. **Build command**: Verify it builds with `docker build -t <tag> .`.
3. **Port exposure**: Expose the port used by the application.
4. **Health check**: Include a health check when the runtime supports one.

### Testing Locally

Before pushing, test locally:

```bash
# Build the image
docker build -t myapp:test .

# Run container
docker run -p 3000:3000 --env-file .env myapp:test

# Test the application
curl http://localhost:3000/health

# Check image size
docker images myapp:test
```

### Build Arguments

If you need build-time variables:

**In Dockerfile:**
```dockerfile
ARG NODE_ENV=production
ARG API_URL

ENV NODE_ENV=${NODE_ENV}
```

**In CI:** Pass only non-secret build arguments required to compile the image:
```yaml
docker build \
  --build-arg NODE_ENV=production \
  --build-arg API_URL="$PUBLIC_API_URL" \
  -t "$CONTAINER_IMAGE:$IMAGE_TAG" .
```

Do not pass credentials or other secrets through build arguments because they
can be retained in image metadata or build history.

---

## Troubleshooting

### Build fails with "Cannot find module"

**Problem**: Dependencies not installed correctly

**Solution:**
- Check package.json is copied before `npm install`
- Use `npm ci` instead of `npm install`
- Ensure lockfile (package-lock.json) is committed

### Image size too large (>1GB)

**Problem**: Including unnecessary files or not using multi-stage

**Solution:**
- Use multi-stage build
- Use Alpine base images
- Add comprehensive .dockerignore
- Clean package manager cache

### Application crashes on startup

**Problem**: Missing environment variables or dependencies

**Solution:**
- Check all required runtime dependencies are in final stage
- Verify environment variables are provided
- Check file permissions and user
- Review application logs: `docker logs <container>`

### Port conflict or not accessible

**Problem**: Port not exposed or binding to wrong interface

**Solution:**
- Ensure `EXPOSE <port>` in Dockerfile
- Application must bind to `0.0.0.0`, not `localhost`
  ```javascript
  // ❌ Wrong
  app.listen(3000, 'localhost')
  
  // ✅ Correct
  app.listen(3000, '0.0.0.0')
  ```

### Permission denied errors

**Problem**: Non-root user can't access files or directories

**Solution:**
- Use `--chown=user:group` when copying files
- Create necessary directories before switching user
- Set correct permissions:
  ```dockerfile
  RUN mkdir -p /app/uploads && \
      chown appuser:appuser /app/uploads
  ```

### Health check always fails

**Problem**: Health endpoint not responding or wrong port

**Solution:**
- Verify health endpoint exists and returns 200
- Check health check uses correct port
- Increase `--start-period` for slow-starting apps
- Test health endpoint in container:
  ```bash
  docker exec <container> curl http://localhost:3000/health
  ```

---

## Validation Checklist

Before committing Dockerfile, verify:

- [ ] Builds successfully locally
- [ ] Uses multi-stage build (if applicable)
- [ ] Final image is based on minimal/Alpine base
- [ ] Non-root user configured
- [ ] Correct port exposed
- [ ] Health check included
- [ ] .dockerignore file exists
- [ ] No secrets or credentials in image
- [ ] Environment variables used for configuration
- [ ] Application accessible at `http://localhost:<port>`
- [ ] Image size is reasonable (<500MB for most apps)
- [ ] All required dependencies included in final stage

---

## Quick Reference: Common Commands

```bash
# Build image
docker build -t myapp:latest .

# Build with specific Dockerfile
docker build -f Dockerfile.prod -t myapp:latest .

# Run container with env file
docker run -p 3000:3000 --env-file .env myapp:latest

# Run container with env vars
docker run -p 3000:3000 -e NODE_ENV=production myapp:latest

# Interactive shell in container
docker run -it myapp:latest sh

# View container logs
docker logs <container-id>

# Inspect running container
docker exec -it <container-id> sh

# Check image size
docker images myapp:latest

# Remove image
docker rmi myapp:latest

# Clean up unused images
docker system prune -a
```

## Additional Resources

- [Docker Best Practices](https://docs.docker.com/develop/dev-best-practices/)
- [Multi-stage Builds](https://docs.docker.com/build/building/multi-stage/)
- [Dockerfile Reference](https://docs.docker.com/engine/reference/builder/)
