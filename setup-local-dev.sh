#!/bin/bash
# HireOne Backend - Local Development Setup Script
# This script sets up the project for local development using SQLite

set -e

echo "🚀 HireOne Backend - Local Development Setup"
echo "=============================================="

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Step 1: Create virtual environment
echo -e "${BLUE}Step 1: Creating virtual environment...${NC}"
if [ ! -d ".venv" ]; then
    python3 -m venv .venv
    echo -e "${GREEN}✓ Virtual environment created${NC}"
else
    echo -e "${YELLOW}✓ Virtual environment already exists${NC}"
fi

# Step 2: Activate virtual environment
echo -e "${BLUE}Step 2: Activating virtual environment...${NC}"
source .venv/bin/activate
echo -e "${GREEN}✓ Virtual environment activated${NC}"

# Step 3: Upgrade pip
echo -e "${BLUE}Step 3: Upgrading pip...${NC}"
pip install --upgrade pip setuptools wheel > /dev/null 2>&1
echo -e "${GREEN}✓ pip upgraded${NC}"

# Step 4: Install dependencies
echo -e "${BLUE}Step 4: Installing dependencies...${NC}"
pip install -r requirements.txt --no-deps > /dev/null 2>&1
pip install -r authapi/requirements.txt --no-deps > /dev/null 2>&1
pip install soupsieve > /dev/null 2>&1
echo -e "${GREEN}✓ Dependencies installed${NC}"

# Step 5: Run migrations
echo -e "${BLUE}Step 5: Running database migrations...${NC}"
cd authapi
export USE_SQLITE=true
python manage.py migrate > /dev/null 2>&1
echo -e "${GREEN}✓ Migrations completed${NC}"

# Step 6: Create superuser (if needed)
echo -e "${BLUE}Step 6: Creating superuser...${NC}"
echo "from django.contrib.auth import get_user_model; User = get_user_model(); User.objects.create_superuser('admin', 'admin@hireone.local', 'admin123') if not User.objects.filter(username='admin').exists() else None" | python manage.py shell > /dev/null 2>&1
echo -e "${GREEN}✓ Superuser created (username: admin, password: admin123)${NC}"

# Step 7: Collect static files
echo -e "${BLUE}Step 7: Collecting static files...${NC}"
python manage.py collectstatic --noinput > /dev/null 2>&1
echo -e "${GREEN}✓ Static files collected${NC}"

echo ""
echo -e "${GREEN}✅ Setup complete!${NC}"
echo ""
echo "To start the development server:"
echo -e "${BLUE}cd authapi${NC}"
echo -e "${BLUE}export USE_SQLITE=true${NC}"
echo -e "${BLUE}python manage.py runserver${NC}"
echo ""
echo "Admin credentials:"
echo "  Username: admin"
echo "  Password: admin123"
echo ""
echo "API will be available at: http://localhost:8000/api/"
