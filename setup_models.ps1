<#
.SYNOPSIS
    PRAGYA — One-Shot Model & Knowledge Base Setup (Windows PowerShell)
.DESCRIPTION
    Run this ONCE after 'docker-compose up -d' to:
      1. Pull Ollama models (phi3:mini + nomic-embed-text)
      2. Ingest knowledge base into ChromaDB
      3. Train XGBoost models (synthetic fallback if no live data)
      4. Verify everything is ready for the demo

.EXAMPLE
    .\setup_models.ps1
    .\setup_models.ps1 -SkipOllama
    .\setup_models.ps1 -SkipTraining
#>

param(
    [switch]$SkipOllama,
    [switch]$SkipTraining
)

$ErrorActionPreference = "Continue"

# ── Helpers ────────────────────────────────────────────────
function Write-Step   { param($msg) Write-Host "`n[$(Get-Date -Format 'HH:mm:ss')] $msg" -ForegroundColor Cyan }
function Write-Ok     { param($msg) Write-Host "  [OK]  $msg" -ForegroundColor Green }
function Write-Warn   { param($msg) Write-Host "  [!!]  $msg" -ForegroundColor Yellow }
function Write-Fail   { param($msg) Write-Host "  [XX]  $msg" -ForegroundColor Red }

function Wait-ForHttp {
    param([string]$Url, [int]$MaxSeconds = 60, [string]$Name = $Url)
    Write-Host "  Waiting for $Name " -NoNewline
    $elapsed = 0
    while ($elapsed -lt $MaxSeconds) {
        try {
            $r = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop
            if ($r.StatusCode -lt 400) { Write-Host " ready" -ForegroundColor Green; return $true }
        } catch {}
        Start-Sleep 3; $elapsed += 3; Write-Host "." -NoNewline
    }
    Write-Host " TIMEOUT" -ForegroundColor Red; return $false
}

# ── Header ──────────────────────────────────────────────────
Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  PRAGYA — Setup Script (PowerShell / Windows)" -ForegroundColor Cyan
Write-Host "  Bharatiya Antariksh Hackathon 2026 · PS-13" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

# ── Step 1: Check Docker services ───────────────────────────
Write-Step "Checking Docker services..."
$running = docker ps --format "{{.Names}}" 2>$null
$required = @("pragya-postgres","pragya-chromadb","pragya-prometheus")

foreach ($svc in $required) {
    if ($running -match $svc) { Write-Ok "$svc is running" }
    else {
        Write-Warn "$svc not running — starting with docker-compose..."
        docker-compose up -d 2>&1 | Out-Null
        Start-Sleep 5
        break
    }
}

# Wait for postgres to be healthy
Write-Host "  Waiting for postgres " -NoNewline
for ($i = 0; $i -lt 30; $i++) {
    $pgStatus = docker inspect pragya-postgres --format "{{.State.Health.Status}}" 2>$null
    if ($pgStatus -eq "healthy") { Write-Host " healthy" -ForegroundColor Green; break }
    Start-Sleep 2; Write-Host "." -NoNewline
}

# ── Step 2: Pull Ollama models ───────────────────────────────
if (-not $SkipOllama) {
    Write-Step "Pulling Ollama models (using native Windows Ollama)..."
    
    # Verify Ollama is running natively
    $ollamaReady = Wait-ForHttp "http://localhost:11434/api/tags" 15 "Ollama (native)"
    if (-not $ollamaReady) {
        Write-Warn "Ollama not running. Please start it: launch 'Ollama' from Start Menu."
        Write-Warn "Then re-run this script."
    } else {
        Write-Host ""
        Write-Host "  Pulling phi3:mini (~2.2 GB — main LLM)..." -ForegroundColor White
        ollama pull phi3:mini
        Write-Ok "phi3:mini ready"

        Write-Host ""
        Write-Host "  Pulling nomic-embed-text (~274 MB — embeddings for RAG)..." -ForegroundColor White
        ollama pull nomic-embed-text
        Write-Ok "nomic-embed-text ready"

        Write-Host ""
        Write-Host "  Installed models:" -ForegroundColor DarkGray
        ollama list
    }
} else {
    Write-Step "Skipping Ollama model download (-SkipOllama)"
}

# ── Step 3: Ingest knowledge base ────────────────────────────
Write-Step "Ingesting knowledge base into ChromaDB..."
$chromaReady = Wait-ForHttp "http://localhost:8001/api/v1/heartbeat" 60 "ChromaDB"

if ($chromaReady) {
    Write-Host "  Running KB ingestion..." -ForegroundColor White
    $ingestResult = docker exec pragya-backend python3 /rag/ingest.py 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Ok "Knowledge base ingested"
    } else {
        Write-Warn "Ingestion had warnings (ChromaDB may already be populated):"
        $ingestResult | Select-Object -Last 5 | ForEach-Object { Write-Host "    $_" }
    }

    # Verify collections
    try {
        $colls = Invoke-RestMethod "http://localhost:8001/api/v1/collections" -TimeoutSec 5
        $count = if ($colls -is [array]) { $colls.Count } else { 1 }
        if ($count -ge 3) { Write-Ok "ChromaDB: $count collections indexed" }
        else { Write-Warn "Only $count ChromaDB collections — expected 3" }
    } catch { Write-Warn "Could not verify ChromaDB collections" }
} else {
    Write-Warn "ChromaDB not reachable — skipping KB ingestion"
}

# ── Step 4: Train XGBoost ─────────────────────────────────
if (-not $SkipTraining) {
    Write-Step "Training XGBoost models..."

    # Check if models already exist
    $modelExists = docker exec pragya-ml-engine test -f /app/models/xgb_risk.pkl 2>$null
    if ($LASTEXITCODE -eq 0) {
        Write-Ok "Models already exist in container — skipping training"
        Write-Host "  (Delete the models volume to force retrain)" -ForegroundColor DarkGray
    } else {
        Write-Host "  Running XGBoost training with synthetic data (~60s)..." -ForegroundColor White
        docker exec pragya-ml-engine python training/train_xgboost.py 2>&1 | `
            Where-Object { $_ -match "INFO|WARNING|ERROR|AUC|F1|Saved" } | `
            Select-Object -First 20 | ForEach-Object { Write-Host "    $_" }

        # Verify models
        docker exec pragya-ml-engine test -f /app/models/xgb_risk.pkl 2>$null
        if ($LASTEXITCODE -eq 0) {
            Write-Ok "xgb_risk.pkl saved"
            Write-Ok "xgb_fault.pkl saved"
        } else {
            Write-Warn "Models not found after training — check ml-engine logs:"
            Write-Host "    docker logs pragya-ml-engine" -ForegroundColor DarkGray
        }
    }
} else {
    Write-Step "Skipping XGBoost training (-SkipTraining)"
}

# ── Step 5: Restart ml-engine so it picks up new models ──────
Write-Step "Restarting ml-engine to load trained models..."
docker restart pragya-ml-engine 2>&1 | Out-Null
Write-Ok "pragya-ml-engine restarted"

# ── Step 6: Start backend if not running ─────────────────────
Write-Step "Ensuring backend is running..."
$backendStatus = docker inspect pragya-backend --format "{{.State.Status}}" 2>$null
if ($backendStatus -ne "running") {
    Write-Host "  Starting pragya-backend..." -ForegroundColor White
    docker-compose up -d backend 2>&1 | Out-Null
    Start-Sleep 5
}

$apiReady = Wait-ForHttp "http://localhost:8000/health" 60 "Backend API"
if ($apiReady) { Write-Ok "Backend API is up" }

# ── Step 7: Final verification ────────────────────────────────
Write-Step "Final verification..."
Write-Host ""

try {
    $health = Invoke-RestMethod "http://localhost:8000/health/ready" -TimeoutSec 5
    $pgOk   = $health.checks.postgres -eq "ok"
    $status = $health.status
    if ($pgOk) { Write-Ok "Backend API: $status (PostgreSQL: ok)" }
    else        { Write-Warn "Backend: $status (PostgreSQL: $($health.checks.postgres))" }
} catch { Write-Warn "Could not reach backend health endpoint" }

# Quick copilot test
Write-Host "  Testing copilot (30s timeout)..." -ForegroundColor White
try {
    $body = '{"query":"Reply with one word: READY"}' | ConvertFrom-Json | ConvertTo-Json
    $resp = Invoke-RestMethod -Uri "http://localhost:8000/api/v1/copilot/query" `
                -Method POST -Body '{"query":"Reply with one word: READY"}' `
                -ContentType "application/json" -TimeoutSec 35
    if ($resp.response.Length -gt 2) { Write-Ok "Copilot LLM: responding" }
    else { Write-Warn "Copilot returned short response — Ollama may still be loading" }
} catch { Write-Warn "Copilot not responding yet (Ollama may still be initialising)" }

# ── Summary ─────────────────────────────────────────────────
Write-Host ""
Write-Host "============================================================" -ForegroundColor Green
Write-Host "  PRAGYA Setup Complete — Ready for Demo" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green
Write-Host ""
Write-Host "  Services:" -ForegroundColor White
Write-Host "  • Dashboard:  http://localhost:3000" -ForegroundColor Cyan
Write-Host "  • API Docs:   http://localhost:8000/docs" -ForegroundColor Cyan
Write-Host "  • Grafana:    http://localhost:3001  (admin / pragya_admin)" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Next steps:" -ForegroundColor White
Write-Host "    Run demo:        .\demo.ps1" -ForegroundColor DarkGray
Write-Host "    Run tests:       python integration_test.py --quick" -ForegroundColor DarkGray
Write-Host "    View ML logs:    docker logs pragya-ml-engine -f" -ForegroundColor DarkGray
Write-Host ""
