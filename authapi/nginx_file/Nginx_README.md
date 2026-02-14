# Nginx Configuration for HireOneAI

This document outlines the steps to configure Nginx for the HireOneAI project.

---

## **Nginx Configuration**

Add the following configuration to your Nginx server:

```nginx
# Redirect HTTP to HTTPS
server {
    listen 80;
    server_name hireoneai.com www.hireoneai.com;
    return 301 https://$host$request_uri;
}

# HTTPS Server
server {
    listen 443 ssl;
    server_name hireoneai.com www.hireoneai.com;

    ssl_certificate /etc/letsencrypt/live/hireoneai.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/hireoneai.com/privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers on;

    # Frontend
    location / {
        root /var/www/hireone-frontend/dist;
        index index.html;
        try_files $uri /index.html;
    }

    # Backend API
    location /api/ {
        proxy_pass http://127.0.0.1:8000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    # Flask Easy Apply
    location /easy-apply/ {
        proxy_pass http://127.0.0.1:5000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

---

## **Steps to Configure Nginx on the Cloud Server**

### **1. Install Nginx**
1. **Update the package list:**
   ```bash
   sudo apt update
   ```
2. **Install Nginx:**
   ```bash
   sudo apt install nginx -y
   ```

### **2. Configure Nginx**
1. **Navigate to the Nginx configuration directory:**
   ```bash
   cd /etc/nginx/sites-available
   ```
2. **Create a new configuration file for your domain:**
   ```bash
   sudo nano hireoneai.com
   ```
3. **Add the provided configuration.**
4. **Enable the configuration:**
   ```bash
   sudo ln -s /etc/nginx/sites-available/hireoneai.com /etc/nginx/sites-enabled/
   ```
5. **Test the Nginx configuration:**
   ```bash
   sudo nginx -t
   ```
6. **Reload Nginx to apply changes:**
   ```bash
   sudo systemctl reload nginx
   ```

### **3. Set Up the Frontend**
1. **Upload the frontend build files to the server:**
   - Place the files in `/var/www/hireone-frontend/dist`.

2. **Ensure proper permissions:**
   ```bash
   sudo chown -R www-data:www-data /var/www/hireone-frontend
   sudo chmod -R 755 /var/www/hireone-frontend
   ```

### **4. Set Up the Backend**
1. **Ensure the Django backend is running:**
   - Start the Django server on port `8000`:
     ```bash
     python manage.py runserver 0.0.0.0:8000
     ```
   - Alternatively, use a process manager like `gunicorn` or `supervisor` for production.

2. **Ensure the Flask Easy Apply service is running:**
   - Start the Flask app on port `5000`:
     ```bash
     flask run --host=0.0.0.0 --port=5000
     ```
   - Use a process manager for production.

### **5. Secure the Server with SSL**
1. **Install Certbot for SSL:**
   ```bash
   sudo apt install certbot python3-certbot-nginx -y
   ```
2. **Obtain an SSL certificate:**
   ```bash
   sudo certbot --nginx -d hireoneai.com -d www.hireoneai.com
   ```
3. **Test SSL auto-renewal:**
   ```bash
   sudo certbot renew --dry-run
   ```

### **6. Restart Services**
1. **Restart Nginx:**
   ```bash
   sudo systemctl restart nginx
   ```
2. **Ensure all services (Django, Flask) are running.

### **7. Verify Deployment**
1. Open a browser and navigate to:
   - `http://hireoneai.com`
   - `http://hireoneai.com/api/`
   - `http://hireoneai.com/easy-apply/`

2. Ensure all routes are working as expected.