#!/bin/bash
# ═══════════════════════════════════════════════════════════
# LuminaLib — Local Setup (No Docker Required)
# ═══════════════════════════════════════════════════════════
set -e

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo ""
echo -e "${GREEN}╔══════════════════════════════════════╗${NC}"
echo -e "${GREEN}║     LuminaLib — Local Setup          ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════╝${NC}"
echo ""

# ── 1. Check Python ──────────────────────────────────────
echo -e "${YELLOW}[1/5]${NC} Checking Python..."
if command -v python3 &>/dev/null; then
    PYTHON=python3
    echo "  ✓ Found $(python3 --version)"
else
    echo -e "  ${RED}✗ Python 3 not found. Install it from https://python.org${NC}"
    exit 1
fi

# ── 2. Create virtual environment ────────────────────────
echo -e "${YELLOW}[2/5]${NC} Creating virtual environment..."
if [ ! -d "venv" ]; then
    $PYTHON -m venv venv
    echo "  ✓ Virtual environment created"
else
    echo "  ✓ Virtual environment already exists"
fi
source venv/bin/activate

# ── 3. Install dependencies ──────────────────────────────
echo -e "${YELLOW}[3/5]${NC} Installing dependencies..."
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt
echo "  ✓ Dependencies installed"

# ── 4. Setup .env for local dev ──────────────────────────
echo -e "${YELLOW}[4/5]${NC} Setting up environment..."
if [ ! -f ".env" ]; then
    cat > .env << 'EOF'
# === Database (local PostgreSQL) ===
DATABASE_URL=postgresql+asyncpg://luminalib:luminalib@localhost:5432/luminalib
POSTGRES_USER=luminalib
POSTGRES_PASSWORD=luminalib
POSTGRES_DB=luminalib

# === JWT ===
JWT_SECRET_KEY=local-dev-secret-change-in-prod
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60

# === Storage ===
STORAGE_BACKEND=local
LOCAL_STORAGE_PATH=./storage/books

# === LLM ===
LLM_BACKEND=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3

# === App ===
APP_HOST=0.0.0.0
APP_PORT=8000
LOG_LEVEL=info
EOF
    echo "  ✓ Created .env file"
else
    echo "  ✓ .env already exists"
fi

# Create storage directory
mkdir -p storage/books
echo "  ✓ Storage directory ready"

# ── 5. Check PostgreSQL ──────────────────────────────────
echo -e "${YELLOW}[5/5]${NC} Checking PostgreSQL..."
if command -v psql &>/dev/null; then
    echo "  ✓ PostgreSQL client found"
    echo ""
    echo -e "${YELLOW}  Make sure PostgreSQL is running and create the database:${NC}"
    echo "    createuser -s luminalib 2>/dev/null || true"
    echo "    createdb -O luminalib luminalib 2>/dev/null || true"
    echo ""
    echo "  Or run these SQL commands in psql:"
    echo "    CREATE USER luminalib WITH PASSWORD 'luminalib';"
    echo "    CREATE DATABASE luminalib OWNER luminalib;"
else
    echo -e "  ${YELLOW}⚠ PostgreSQL not detected.${NC}"
    echo "    Install it: brew install postgresql@16 && brew services start postgresql@16"
    echo ""
    echo "  Then create the database:"
    echo "    createuser -s luminalib"
    echo "    createdb -O luminalib luminalib"
fi

echo ""
echo -e "${GREEN}═══════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  Setup complete! To start LuminaLib:${NC}"
echo ""
echo "    source venv/bin/activate"
echo "    uvicorn app.main:app --reload"
echo ""
echo -e "  Then open ${GREEN}http://localhost:8000${NC} in your browser"
echo ""
echo -e "${YELLOW}  Optional — Install Ollama for AI features:${NC}"
echo "    brew install ollama"
echo "    ollama serve  (in another terminal)"
echo "    ollama pull llama3"
echo -e "${GREEN}═══════════════════════════════════════════════════${NC}"
echo ""
