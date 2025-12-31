"""
API Flask SEMPLIFICATA per Render.com
Versione senza Open3D - usa solo numpy e sklearn
"""

from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from werkzeug.utils import secure_filename
import numpy as np
import laspy
from sklearn.cluster import DBSCAN
from sklearn.neighbors import NearestNeighbors
import os
import uuid
from datetime import datetime

app = Flask(__name__)
CORS(app)

# Configurazione
UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs'
ALLOWED_EXTENSIONS = {'las', 'laz'}
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['OUTPUT_FOLDER'] = OUTPUT_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def voxel_downsample(points, voxel_size):
    """Downsampling manuale senza Open3D"""
    if len(points) == 0:
        return points
    
    # Calcola grid
    min_bound = points.min(axis=0)
    voxel_indices = ((points - min_bound) / voxel_size).astype(int)
    
    # Usa dizionario per mantenere un punto per voxel
    voxel_dict = {}
    for i, idx in enumerate(voxel_indices):
        key = tuple(idx)
        if key not in voxel_dict:
            voxel_dict[key] = points[i]
    
    return np.array(list(voxel_dict.values()))


def estimate_normals_simple(points, k=20):
    """Stima normali usando PCA locale"""
    if len(points) < k:
        return np.zeros_like(points)
    
    nbrs = NearestNeighbors(n_neighbors=k).fit(points)
    normals = np.zeros_like(points)
    
    for i, point in enumerate(points):
        _, indices = nbrs.kneighbors([point])
        neighbors = points[indices[0]]
        
        # PCA per trovare normale
        centered = neighbors - neighbors.mean(axis=0)
        cov = np.cov(centered.T)
        eigenvalues, eigenvectors = np.linalg.eig(cov)
        
        # Normale = autovettore con autovalore minimo
        normal = eigenvectors[:, eigenvalues.argmin()]
        normals[i] = normal
    
    return normals


def ransac_plane(points, threshold=0.02, max_iterations=1000):
    """RANSAC per identificare piano"""
    best_plane = None
    best_inliers = []
    
    for _ in range(max_iterations):
        # Campiona 3 punti random
        sample_indices = np.random.choice(len(points), 3, replace=False)
        sample = points[sample_indices]
        
        # Calcola piano dai 3 punti
        v1 = sample[1] - sample[0]
        v2 = sample[2] - sample[0]
        normal = np.cross(v1, v2)
        
        if np.linalg.norm(normal) < 1e-6:
            continue
        
        normal = normal / np.linalg.norm(normal)
        d = -np.dot(normal, sample[0])
        
        # Trova inliers
        distances = np.abs(np.dot(points, normal) + d)
        inliers = np.where(distances < threshold)[0]
        
        # Migliora se più inliers
        if len(inliers) > len(best_inliers):
            best_inliers = inliers
            best_plane = np.append(normal, d)
    
    return best_plane, best_inliers


class SimpleSegmenter:
    """Segmentatore semplificato senza Open3D"""
    
    def __init__(self, config):
        self.voxel_size = config.get('voxel_size', 0.01)
        self.plane_threshold = config.get('plane_threshold', 0.02)
        self.dbscan_eps = config.get('dbscan_eps', 0.05)
        self.dbscan_min_samples = config.get('dbscan_min_samples', 10)
        self.min_cluster_size = config.get('min_cluster_size', 30)
        
    def process(self, las_file_path):
        """Processa nuvola di punti"""
        
        # Leggi LAS
        las = laspy.read(las_file_path)
        points = np.vstack((las.x, las.y, las.z)).transpose()
        
        print(f"Punti originali: {len(points)}")
        
        # Downsampling
        if len(points) > 50000:
            points_down = voxel_downsample(points, self.voxel_size)
            print(f"Punti dopo downsampling: {len(points_down)}")
        else:
            points_down = points.copy()
        
        # Segmentazione piani
        planes = []
        remaining_points = points_down.copy()
        
        for i in range(3):  # Max 3 piani
            if len(remaining_points) < 100:
                break
            
            plane_model, inliers = ransac_plane(
                remaining_points, 
                threshold=self.plane_threshold,
                max_iterations=1000
            )
            
            if plane_model is None or len(inliers) < 100:
                break
            
            print(f"Piano {i+1}: {len(inliers)} punti")
            planes.append({
                'model': plane_model.tolist(),
                'num_points': len(inliers)
            })
            
            # Rimuovi inliers
            mask = np.ones(len(remaining_points), dtype=bool)
            mask[inliers] = False
            remaining_points = remaining_points[mask]
        
        print(f"Punti rimanenti per clustering: {len(remaining_points)}")
        
        # Clustering oggetti
        if len(remaining_points) > 0:
            clustering = DBSCAN(
                eps=self.dbscan_eps,
                min_samples=self.dbscan_min_samples
            ).fit(remaining_points)
            
            labels = clustering.labels_
            n_clusters = len(set(labels)) - (1 if -1 in labels else 0)
            
            # Filtra cluster piccoli
            valid_clusters = 0
            for cluster_id in range(n_clusters):
                if np.sum(labels == cluster_id) >= self.min_cluster_size:
                    valid_clusters += 1
        else:
            labels = np.array([])
            valid_clusters = 0
        
        print(f"Oggetti trovati: {valid_clusters}")
        
        # Crea labels per nuvola completa
        full_labels = self.assign_labels(points, points_down, planes, remaining_points, labels)
        
        # Salva LAS
        output_path = las_file_path.replace('.las', '_segmented.las')
        las_out = laspy.LasData(las.header)
        las_out.points = las.points
        
        try:
            las_out.add_extra_dim(laspy.ExtraBytesParams(name="segment_id", type=np.uint16))
            las_out.segment_id = full_labels.astype(np.uint16)
        except:
            las_out.classification = np.clip(full_labels, 0, 255).astype(np.uint8)
        
        las_out.write(output_path)
        
        # Preview
        preview = self.generate_preview(points, full_labels)
        
        return {
            'num_points': len(points),
            'num_planes': len(planes),
            'num_objects': valid_clusters,
            'output_file': os.path.basename(output_path),
            'preview': preview
        }
    
    def assign_labels(self, original_points, processed_points, planes, object_points, object_labels):
        """Assegna labels usando nearest neighbor manuale"""
        
        labels = np.zeros(len(original_points), dtype=int)
        
        if len(processed_points) == 0:
            return labels
        
        # Nearest neighbor
        nbrs = NearestNeighbors(n_neighbors=1).fit(processed_points)
        _, indices = nbrs.kneighbors(original_points)
        indices = indices.flatten()
        
        # Crea mapping
        point_labels = np.zeros(len(processed_points), dtype=int)
        
        # Label per oggetti
        if len(object_points) > 0 and len(object_labels) > 0:
            obj_nbrs = NearestNeighbors(n_neighbors=1).fit(object_points)
            obj_distances, obj_indices = obj_nbrs.kneighbors(processed_points)
            
            for i, (dist, idx) in enumerate(zip(obj_distances.flatten(), obj_indices.flatten())):
                if dist < self.dbscan_eps:
                    label = object_labels[idx]
                    if label >= 0:
                        point_labels[i] = len(planes) + 1 + label
        
        # Assegna a punti originali
        labels = point_labels[indices]
        
        return labels
    
    def generate_preview(self, points, labels, max_points=50000):
        """Genera preview downsampled"""
        
        if len(points) > max_points:
            step = len(points) // max_points
            points = points[::step]
            labels = labels[::step]
        
        # Colori
        max_label = labels.max() if len(labels) > 0 else 0
        colors = np.zeros((len(points), 3))
        
        np.random.seed(42)
        for label in range(1, int(max_label) + 1):
            mask = labels == label
            colors[mask] = np.random.rand(3)
        
        colors[labels == 0] = [0.5, 0.5, 0.5]
        
        return {
            'positions': points.tolist(),
            'colors': colors.tolist(),
            'num_points': len(points)
        }


@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check"""
    return jsonify({
        'status': 'ok',
        'version': 'simple-1.0',
        'timestamp': datetime.now().isoformat()
    })


@app.route('/api/segment', methods=['POST'])
def segment_cloud():
    """Endpoint segmentazione"""
    
    if 'file' not in request.files:
        return jsonify({'error': 'Nessun file caricato'}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({'error': 'Nome file vuoto'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'Formato non supportato'}), 400
    
    # Parametri
    config = {
        'voxel_size': float(request.form.get('voxel_size', 0.01)),
        'plane_threshold': float(request.form.get('plane_threshold', 0.02)),
        'dbscan_eps': float(request.form.get('dbscan_eps', 0.05)),
        'dbscan_min_samples': int(request.form.get('dbscan_min_samples', 10)),
        'min_cluster_size': int(request.form.get('min_cluster_size', 30))
    }
    
    # Salva file
    job_id = str(uuid.uuid4())
    filename = secure_filename(file.filename)
    input_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{job_id}_{filename}")
    file.save(input_path)
    
    try:
        # Processa
        segmenter = SimpleSegmenter(config)
        result = segmenter.process(input_path)
        
        result['job_id'] = job_id
        result['input_file'] = filename
        
        return jsonify(result)
        
    except Exception as e:
        print(f"Errore: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/download/<job_id>/<filename>', methods=['GET'])
def download_file(job_id, filename):
    """Download file"""
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{job_id}_{filename}")
    
    if not os.path.exists(file_path):
        return jsonify({'error': 'File non trovato'}), 404
    
    return send_file(file_path, as_attachment=True)


@app.route('/api/config/presets', methods=['GET'])
def get_presets():
    """Preset configurazione"""
    return jsonify({
        'presets': {
            'default': {
                'name': 'Default',
                'voxel_size': 0.01,
                'plane_threshold': 0.02,
                'dbscan_eps': 0.05,
                'dbscan_min_samples': 10,
                'min_cluster_size': 30
            },
            'precise': {
                'name': 'Alta Precisione',
                'voxel_size': 0.005,
                'plane_threshold': 0.01,
                'dbscan_eps': 0.03,
                'dbscan_min_samples': 15,
                'min_cluster_size': 20
            },
            'fast': {
                'name': 'Veloce',
                'voxel_size': 0.02,
                'plane_threshold': 0.03,
                'dbscan_eps': 0.08,
                'dbscan_min_samples': 5,
                'min_cluster_size': 50
            }
        }
    })


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
