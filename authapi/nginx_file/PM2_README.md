# PM2 Configuration for HireOneAI

This document outlines the steps to configure and manage the Django backend and Flask Easy Apply services using PM2.

---

## **PM2 Ecosystem File**

The PM2 ecosystem file defines the configuration for both the Django backend and Flask Easy Apply services. Below is the content of the `ecosystem.config.js` file:

```javascript
module.exports = {
  apps: [
    {
      name: "hireone-django", // Django Backend
      script: "manage.py",
      args: "runserver 0.0.0.0:8000",
      interpreter: "/usr/bin/python3",
      cwd: "/var/www/hireone-backend",
      autorestart: true,
      watch: false,
      max_memory_restart: "500M",
    },
    {
      name: "hireone-flask", // Flask Easy Apply
      script: "flask",
      args: "run --host=0.0.0.0 --port=5000",
      interpreter: "/usr/bin/python3",
      cwd: "/var/www/hireone-flask",
      autorestart: true,
      watch: false,
      max_memory_restart: "500M",
    },
  ],
};
```

---

## **Steps to Set Up PM2**

### **1. Install PM2**
1. **Install Node.js and npm (if not already installed):**
   ```bash
   sudo apt update
   sudo apt install nodejs npm -y
   ```
2. **Install PM2 globally:**
   ```bash
   sudo npm install -g pm2
   ```

### **2. Start Applications with PM2**
1. **Navigate to the directory containing the `ecosystem.config.js` file:**
   ```bash
   cd /var/www/hireone
   ```
2. **Start the applications using the ecosystem file:**
   ```bash
   pm2 start ecosystem.config.js
   ```
3. **Check the status of the applications:**
   ```bash
   pm2 status
   ```

### **3. Enable PM2 Startup on Boot**
1. **Generate a startup script for your server:**
   ```bash
   pm2 startup
   ```
2. **Follow the instructions provided by PM2 to enable the startup script. For example:**
   ```bash
   sudo env PATH=$PATH:/usr/bin pm2 startup systemd -u <your-username> --hp /home/<your-username>
   ```
3. **Save the current PM2 process list to start on boot:**
   ```bash
   pm2 save
   ```

### **4. Manage Applications with PM2**
- **Restart all applications:**
  ```bash
  pm2 restart all
  ```
- **Stop all applications:**
  ```bash
  pm2 stop all
  ```
- **View logs for an application:**
  ```bash
  pm2 logs hireone-django
  pm2 logs hireone-flask
  ```

---

## **Verify Deployment**
1. Open a browser and navigate to:
   - `http://hireoneai.com/api/` for the Django backend.
   - `http://hireoneai.com/easy-apply/` for the Flask app.
2. Ensure both services are running and accessible.