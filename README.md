# 🎯 Point Cloud Segmenter - Web Application

Applicazione web completa per la segmentazione di nuvole di punti LAS/LAZ, ottimizzata per l'identificazione automatica di oggetti in scene indoor (sedie, tavoli, mobili).

## ✨ Caratteristiche

- 📤 **Upload file LAS/LAZ** fino a 100MB
- 🤖 **Segmentazione automatica** con algoritmi avanzati (RANSAC + DBSCAN)
- 🎨 **Visualizzazione 3D interattiva** in tempo reale
- ⚙️ **Parametri configurabili** con preset predefiniti
- ⬇️ **Download risultati** in formato LAS
- 🔗 **Integrazione WordPress** facile tramite shortcode
- 🐳 **Docker ready** per deployment rapido

---

## 🏗️ Architettura

```
┌─────────────────────────────────────────┐
│          WordPress Frontend             │
│  (HTML + JavaScript + Three.js)         │
└────────────────┬────────────────────────┘
                 │ HTTP/AJAX
                 ▼
┌─────────────────────────────────────────┐
│         Flask REST API                  │
│  (Python Backend)                       │
├─────────────────────────────────────────┤
│  • Upload handler                       │
│  • Point cloud processing               │
│  • RANSAC plane segmentation            │
│  • DBSCAN clustering                    │
│  • 3D preview generation                │
│  • LAS file export                      │
└─────────────────────────────────────────┘
```

---

## 🚀 Quick Start

### Opzione 1: Windows (Locale)

```bash
# 1. Scarica i file
cd C:\path\to\webapp

# 2. Doppio click su:
start_windows.bat

# 3. Apri browser su:
http://localhost:5000/api/health
```

### Opzione 2: Docker

```bash
# 1. Build e avvio
docker-compose up -d

# 2. Verifica
curl http://localhost:5000/api/health

# 3. Stop
docker-compose down
```

### Opzione 3: Cloud Deploy (Render.com)

Leggi guida dettagliata: [INSTALLATION_GUIDE.md](INSTALLATION_GUIDE.md)

---

## 📁 Struttura Progetto

```
webapp/
├── app.py                      # Backend Flask API
├── index.html                  # Frontend web app
├── requirements.txt            # Dipendenze Python
├── Dockerfile                  # Container config
├── docker-compose.yml          # Orchestrazione Docker
├── start_windows.bat           # Script avvio Windows
├── INSTALLATION_GUIDE.md       # Guida completa
├── uploads/                    # File caricati (auto-created)
└── outputs/                    # File processati (auto-created)
```

---

## 🎮 Come Usare

### 1. Avvia Backend
```bash
python app.py
# API disponibile su http://localhost:5000
```

### 2. Apri Frontend
Apri `index.html` in browser o integra in WordPress

### 3. Carica File LAS
- Drag & drop o click per selezionare
- Formati: .las, .laz
- Max: 100MB

### 4. Configura Parametri
Scegli preset o regola manualmente:
- **Default**: Buon equilibrio velocità/qualità
- **Alta Precisione**: Migliore qualità, più lento
- **Veloce**: Processamento rapido

### 5. Avvia Segmentazione
Click su "Avvia Segmentazione" e attendi

### 6. Visualizza Risultati
- Statistiche: punti, piani, oggetti
- Viewer 3D interattivo
- Download file segmentato

---

## 🔧 Configurazione API

### Parametri Segmentazione

| Parametro | Default | Range | Descrizione |
|-----------|---------|-------|-------------|
| `voxel_size` | 0.01 | 0.005-0.05 | Risoluzione downsampling (m) |
| `plane_threshold` | 0.02 | 0.005-0.1 | Tolleranza RANSAC (m) |
| `dbscan_eps` | 0.05 | 0.01-0.2 | Distanza max clustering (m) - **CRITICO!** |
| `dbscan_min_samples` | 10 | 3-50 | Punti min per core sample |
| `min_cluster_size` | 30 | 10-200 | Punti min per oggetto |

### Endpoint API

#### `GET /api/health`
Verifica stato server
```bash
curl http://localhost:5000/api/health
```

#### `POST /api/segment`
Segmenta nuvola di punti
```bash
curl -X POST \
  -F "file=@input.las" \
  -F "dbscan_eps=0.05" \
  http://localhost:5000/api/segment
```

#### `GET /api/download/{job_id}/{filename}`
Scarica file processato
```bash
curl http://localhost:5000/api/download/{job_id}/output.las -o result.las
```

#### `GET /api/config/presets`
Ottieni preset configurazione
```bash
curl http://localhost:5000/api/config/presets
```

---

## 🔗 Integrazione WordPress

### Metodo 1: Plugin (Consigliato)

```php
// In functions.php o plugin custom
add_shortcode('pointcloud_app', function($atts) {
    $atts = shortcode_atts([
        'api_url' => 'http://localhost:5000/api'
    ], $atts);
    
    return '<iframe src="/path/to/index.html" 
            width="100%" height="1200px" frameborder="0"></iframe>';
});
```

Usa in pagina:
```
[pointcloud_app api_url="https://api.tuosito.com/api"]
```

### Metodo 2: Incorporamento Diretto

```html
<!-- In pagina WordPress (modalità HTML) -->
<iframe 
    src="/wp-content/uploads/pointcloud/index.html"
    width="100%" 
    height="1200px" 
    frameborder="0">
</iframe>
```

Leggi guida completa: [INSTALLATION_GUIDE.md](INSTALLATION_GUIDE.md)

---

## 🐳 Docker Deployment

### Build Immagine
```bash
docker build -t pointcloud-api .
```

### Run Container
```bash
docker run -d \
  -p 5000:5000 \
  -v $(pwd)/uploads:/app/uploads \
  -v $(pwd)/outputs:/app/outputs \
  --name pointcloud-api \
  pointcloud-api
```

### Con Docker Compose
```bash
# Avvia
docker-compose up -d

# Logs
docker-compose logs -f

# Stop
docker-compose down

# Rebuild
docker-compose up -d --build
```

---

## 📊 Performance

### Tempi di Processamento (circa)

| Punti | Downsampled | Tempo | RAM |
|-------|-------------|-------|-----|
| 100K | 10K | ~5s | 500MB |
| 500K | 50K | ~15s | 1GB |
| 1M | 100K | ~30s | 2GB |
| 5M | 250K | ~90s | 4GB |

### Ottimizzazioni

1. **Aumenta Workers**:
   ```bash
   gunicorn -w 8 app:app  # 8 worker processes
   ```

2. **Riduci Preview Points**:
   ```python
   # In app.py
   def generate_preview(self, points, labels, max_points=20000):
   ```

3. **Usa Redis Caching** (opzionale):
   ```python
   from flask_caching import Cache
   cache = Cache(app, config={'CACHE_TYPE': 'redis'})
   ```

---

## 🛡️ Sicurezza

### Rate Limiting
```python
from flask_limiter import Limiter

limiter = Limiter(app, key_func=lambda: request.remote_addr)

@app.route('/api/segment')
@limiter.limit("10 per hour")
def segment_cloud():
    ...
```

### CORS Produzione
```python
CORS(app, resources={
    r"/api/*": {
        "origins": ["https://tuosito.com"],
        "methods": ["GET", "POST"]
    }
})
```

### File Validation
- Verifica estensioni (.las, .laz)
- Limite dimensione (100MB)
- Sanitizzazione filename
- Timeout processamento

---

## 🔍 Troubleshooting

### "Connection Refused"
✅ Verifica server sia attivo: `curl http://localhost:5000/api/health`
✅ Controlla firewall/antivirus
✅ Verifica URL API in `index.html`

### "CORS Policy Error"
✅ Aggiungi CORS in `app.py`: `CORS(app)`
✅ Verifica dominio in whitelist

### "File Too Large"
✅ Aumenta limite in `app.py`:
```python
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024
```

### Processamento Lento
✅ Riduci `voxel_size` per downsampling più aggressivo
✅ Aumenta workers Gunicorn
✅ Usa server più potente

---

## 📚 Documentazione Completa

- [INSTALLATION_GUIDE.md](INSTALLATION_GUIDE.md) - Setup e deployment dettagliato
- [API_REFERENCE.md] - Documentazione endpoint (TODO)
- [WORDPRESS_INTEGRATION.md] - Guida WordPress (TODO)

---

## 🤝 Contributi

Contributi benvenuti! Per bug o features:
1. Fork repository
2. Crea branch (`git checkout -b feature/AmazingFeature`)
3. Commit (`git commit -m 'Add AmazingFeature'`)
4. Push (`git push origin feature/AmazingFeature`)
5. Open Pull Request

---

## 📄 Licenza

MIT License - Libero per uso personale e commerciale

---

## 🙏 Credits

- **Flask** - Web framework
- **Open3D** - Point cloud processing
- **Three.js** - 3D visualization
- **scikit-learn** - Machine learning (DBSCAN)
- **laspy** - LAS file I/O

---

## 📧 Supporto

Per domande o supporto:
- 📝 Issue tracker: GitHub Issues
- 📧 Email: [tua-email]
- 💬 Discord: [tuo-server] (opzionale)

---

**Made with ❤️ for the Point Cloud Community**
