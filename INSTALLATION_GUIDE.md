# 🚀 GUIDA COMPLETA: Integrazione App Web in WordPress

## 📋 Indice
1. [Setup Backend (Python API)](#setup-backend)
2. [Integrazione Frontend in WordPress](#integrazione-wordpress)
3. [Deployment Produzione](#deployment-produzione)
4. [Risoluzione Problemi](#troubleshooting)

---

## 1️⃣ SETUP BACKEND (Python API)

### Opzione A: Server Windows Locale

#### Step 1: Installa Python e Dipendenze
```bash
# Apri Anaconda Prompt o CMD

# Crea ambiente virtuale
conda create -n pointcloud_web python=3.10
conda activate pointcloud_web

# Naviga nella cartella dell'app
cd C:\path\to\webapp

# Installa dipendenze
pip install -r requirements.txt
```

#### Step 2: Avvia il Server
```bash
# Modalità sviluppo (con auto-reload)
python app.py

# Modalità produzione
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

Il server sarà disponibile su: `http://localhost:5000`

#### Step 3: Test dell'API
Apri browser e vai a: `http://localhost:5000/api/health`
Dovresti vedere: `{"status": "ok", "timestamp": "..."}`

---

### Opzione B: Server Cloud (Consigliato per Produzione)

#### Servizi Consigliati:
- **Render.com** (gratuito con limitazioni)
- **Railway.app** (gratuito inizialmente)
- **DigitalOcean App Platform** (economico)
- **AWS EC2** (scalabile)

#### Esempio: Deploy su Render.com

1. **Crea account su** https://render.com

2. **Carica codice su GitHub**
   ```bash
   git init
   git add .
   git commit -m "Initial commit"
   git remote add origin https://github.com/tuonome/pointcloud-api.git
   git push -u origin main
   ```

3. **Crea Web Service su Render**
   - Clicca "New +" → "Web Service"
   - Connetti repository GitHub
   - Configura:
     - **Build Command**: `pip install -r requirements.txt`
     - **Start Command**: `gunicorn -w 4 -b 0.0.0.0:$PORT app:app`
     - **Environment**: Python 3.10

4. **Deploy!**
   Render assegnerà un URL tipo: `https://tua-app.onrender.com`

---

## 2️⃣ INTEGRAZIONE FRONTEND IN WORDPRESS

### Metodo 1: Plugin Custom (Consigliato)

#### Step 1: Crea Plugin WordPress

Crea cartella: `wp-content/plugins/pointcloud-segmenter/`

File: `pointcloud-segmenter.php`
```php
<?php
/**
 * Plugin Name: 3D Point Cloud Segmenter
 * Description: Segmentazione nuvole di punti LAS/LAZ
 * Version: 1.0
 * Author: Il Tuo Nome
 */

// Shortcode per incorporare l'app
function pointcloud_segmenter_shortcode($atts) {
    $atts = shortcode_atts(array(
        'api_url' => 'http://localhost:5000/api'  // Cambia con il tuo URL API
    ), $atts);
    
    // Enqueue scripts
    wp_enqueue_script('threejs', 'https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js', array(), null, true);
    wp_enqueue_script('orbit-controls', 'https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js', array('threejs'), null, true);
    
    // Inline script per API URL
    wp_add_inline_script('threejs', "const API_URL = '{$atts['api_url']}';", 'before');
    
    // Includi il contenuto HTML
    ob_start();
    include(plugin_dir_path(__FILE__) . 'templates/app.html');
    return ob_get_clean();
}
add_shortcode('pointcloud_segmenter', 'pointcloud_segmenter_shortcode');

// Enqueue CSS
function pointcloud_segmenter_styles() {
    wp_enqueue_style('pointcloud-style', plugin_dir_url(__FILE__) . 'assets/style.css');
}
add_action('wp_enqueue_scripts', 'pointcloud_segmenter_styles');
?>
```

#### Step 2: Struttura Plugin
```
wp-content/plugins/pointcloud-segmenter/
├── pointcloud-segmenter.php
├── templates/
│   └── app.html          (copia index.html, rimuovi <html>, <head>, <body>)
└── assets/
    ├── style.css         (estrai CSS da index.html)
    └── script.js         (estrai JavaScript da index.html)
```

#### Step 3: Attiva Plugin
1. WordPress Admin → Plugin → Attiva "3D Point Cloud Segmenter"

#### Step 4: Usa lo Shortcode
Crea/modifica una pagina WordPress e inserisci:
```
[pointcloud_segmenter api_url="https://tua-api.onrender.com/api"]
```

---

### Metodo 2: Incorporamento Diretto (Più Semplice)

#### Step 1: Carica HTML su WordPress

1. **Carica index.html** in Media Library o via FTP in:
   `/wp-content/uploads/pointcloud-app/index.html`

2. **Modifica URL API** nel file HTML:
   ```javascript
   const API_URL = 'https://tua-api.onrender.com/api';
   ```

#### Step 2: Incorpora con iFrame

Crea pagina WordPress e usa HTML custom:
```html
<iframe 
    src="/wp-content/uploads/pointcloud-app/index.html" 
    width="100%" 
    height="1200px" 
    frameborder="0">
</iframe>
```

Oppure usa plugin "HTML5 iFrame" o "Advanced iFrame".

---

### Metodo 3: Elementor/WPBakery (Visual Builder)

#### Con Elementor:
1. Aggiungi widget "HTML"
2. Incolla il contenuto di `index.html`
3. Modifica `API_URL` nel JavaScript

#### Con WPBakery:
1. Aggiungi elemento "Raw HTML"
2. Incolla codice
3. Pubblica

---

## 3️⃣ DEPLOYMENT PRODUZIONE

### Checklist Pre-Produzione

✅ **Backend**
- [ ] Debug mode disabilitato (`app.run(debug=False)`)
- [ ] CORS configurato solo per dominio WordPress
- [ ] Gestione errori completa
- [ ] Logging configurato
- [ ] Limiti rate limiting
- [ ] File temporanei puliti automaticamente

✅ **Frontend**
- [ ] URL API configurato correttamente
- [ ] Gestione errori di rete
- [ ] Loading states visibili
- [ ] Validazione input lato client
- [ ] Responsive design testato

✅ **Server**
- [ ] HTTPS abilitato (SSL certificate)
- [ ] Firewall configurato
- [ ] Backup automatici
- [ ] Monitoring attivo

---

### Configurazione CORS Produzione

In `app.py`, cambia:
```python
# Da:
CORS(app)

# A:
CORS(app, resources={
    r"/api/*": {
        "origins": ["https://tuosito.com"],  # Dominio WordPress
        "methods": ["GET", "POST"],
        "allow_headers": ["Content-Type"]
    }
})
```

---

### SSL/HTTPS (Obbligatorio per Produzione)

#### Opzione 1: Let's Encrypt (Gratuito)
```bash
# Su server Linux
sudo apt install certbot
sudo certbot --nginx -d api.tuosito.com
```

#### Opzione 2: Cloudflare (Facile)
1. Aggiungi dominio a Cloudflare
2. Configura DNS record
3. SSL automatico abilitato

---

### Configurazione Nginx (Reverse Proxy)

File: `/etc/nginx/sites-available/pointcloud-api`
```nginx
server {
    listen 80;
    server_name api.tuosito.com;
    
    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        
        # Aumenta timeout per file grandi
        proxy_read_timeout 300;
        proxy_connect_timeout 300;
        proxy_send_timeout 300;
    }
    
    # Limita dimensione upload
    client_max_body_size 100M;
}
```

Attiva:
```bash
sudo ln -s /etc/nginx/sites-available/pointcloud-api /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

---

## 4️⃣ RISOLUZIONE PROBLEMI

### Errore: CORS Policy

**Sintomo**: Console browser mostra "blocked by CORS policy"

**Soluzione**:
```python
# In app.py
from flask_cors import CORS
CORS(app, resources={r"/api/*": {"origins": "*"}})  # Sviluppo
# Oppure
CORS(app, resources={r"/api/*": {"origins": "https://tuosito.com"}})  # Produzione
```

---

### Errore: Connection Refused

**Sintomo**: Frontend non riesce a contattare API

**Verifica**:
1. API server è in esecuzione? → `curl http://localhost:5000/api/health`
2. Firewall blocca porta 5000? → Apri porta
3. URL API corretto nel frontend?

---

### Errore: File Too Large

**Sintomo**: Upload fallisce per file grandi

**Soluzione**:
```python
# In app.py
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024  # 200MB
```

```nginx
# In nginx.conf
client_max_body_size 200M;
```

---

### Performance Lente

**Ottimizzazioni**:
1. **Aumenta workers Gunicorn**:
   ```bash
   gunicorn -w 8 -b 0.0.0.0:5000 app:app
   ```

2. **Redis per caching** (opzionale):
   ```python
   from flask_caching import Cache
   cache = Cache(app, config={'CACHE_TYPE': 'redis'})
   ```

3. **Limita preview 3D**:
   In `app.py`, modifica `max_points` in `generate_preview()`:
   ```python
   def generate_preview(self, points, labels, max_points=20000):  # Riduci
   ```

---

## 🎯 ESEMPIO COMPLETO: Setup Rapido

### 1. Backend su Render.com (5 minuti)
```bash
# 1. Crea repo GitHub
git init
git add .
git commit -m "Point cloud app"
git push

# 2. Vai su render.com
# 3. New Web Service → GitHub repo
# 4. Build: pip install -r requirements.txt
# 5. Start: gunicorn -w 4 -b 0.0.0.0:$PORT app:app
# 6. Deploy! → Ottieni URL: https://pointcloud-api.onrender.com
```

### 2. Frontend in WordPress (3 minuti)
```bash
# 1. WordPress Admin → Pagine → Aggiungi
# 2. Passa a HTML mode
# 3. Incolla index.html
# 4. Cambia API_URL a: https://pointcloud-api.onrender.com/api
# 5. Pubblica!
```

---

## 📱 CONTATTO E SUPPORTO

Per problemi o domande:
- Check documentazione API: `/api/health`
- Test con Postman/Insomnia
- Verifica logs: `tail -f gunicorn.log`

---

## 🔐 SICUREZZA PRODUZIONE

### Best Practices:
1. **Rate Limiting**:
   ```python
   from flask_limiter import Limiter
   limiter = Limiter(app, key_func=lambda: request.remote_addr)
   
   @app.route('/api/segment', methods=['POST'])
   @limiter.limit("10 per hour")  # Max 10 upload/ora
   def segment_cloud():
       ...
   ```

2. **Validazione Input**:
   - Verifica estensione file
   - Controlla dimensione
   - Sanitizza parametri

3. **Cleanup Automatico**:
   ```python
   # Cron job per pulire file vecchi
   find uploads/ -type f -mtime +1 -delete  # Cancella file > 1 giorno
   ```

4. **Monitoring**:
   - Usa Sentry per error tracking
   - CloudWatch/Datadog per metrics
   - Uptime monitoring (UptimeRobot)

---

**🎉 Complimenti! La tua app web è pronta per WordPress!**
