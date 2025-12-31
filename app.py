"""
API Flask per segmentazione nuvole di punti LAS
Backend per applicazione web WordPress
"""

from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from werkzeug.utils import secure_filename
import numpy as np
import laspy
import open3d as o3d
from sklearn.cluster import DBSCAN
import os
import tempfile
import uuid
from datetime import datetime
import json

app = Flask(__name__)

CORS(app, resources={
       r"/api/*": {
           "origins": "*",  # Permetti tutti i domini
           "methods": ["GET", "POST"],
           "allow_headers": ["Content-Type"]
       }
   })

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


class PointCloudSegmenter:
    """Versione semplificata per web"""
    
    def __init__(self, config):
        self.voxel_size = config.get('voxel_size', 0.01)
        self.plane_threshold = config.get('plane_threshold', 0.02)
        self.dbscan_eps = config.get('dbscan_eps', 0.05)
        self.dbscan_min_samples = config.get('dbscan_min_samples', 10)
        self.min_cluster_size = config.get('min_cluster_size', 30)
        
    def process(self, las_file_path, progress_callback=None):
        """Esegue segmentazione e restituisce risultati"""
        
        if progress_callback:
            progress_callback(10, "Lettura file LAS...")
        
        # Leggi LAS
        las = laspy.read(las_file_path)
        points = np.vstack((las.x, las.y, las.z)).transpose()
        
        if progress_callback:
            progress_callback(20, f"Caricati {len(points)} punti")
        
        # Preprocessing
        pcd = o3d.geometry.PointCloud()
        pcd.points = o3d.utility.Vector3dVector(points)
        
        if progress_callback:
            progress_callback(30, "Downsampling...")
        
        pcd_down = pcd.voxel_down_sample(voxel_size=self.voxel_size)
        
        if progress_callback:
            progress_callback(40, "Calcolo normali...")
        
        pcd_down.estimate_normals(
            search_param=o3d.geometry.KDTreeSearchParamHybrid(
                radius=0.05, max_nn=30
            )
        )
        
        if progress_callback:
            progress_callback(50, "Segmentazione piani RANSAC...")
        
        # Segmenta piani
        planes = []
        remaining_pcd = pcd_down
        
        for i in range(3):
            if len(remaining_pcd.points) < 100:
                break
            
            plane_model, inliers = remaining_pcd.segment_plane(
                distance_threshold=self.plane_threshold,
                ransac_n=3,
                num_iterations=1000
            )
            
            if len(inliers) < 100:
                break
            
            planes.append({
                'model': plane_model.tolist(),
                'num_points': len(inliers)
            })
            
            remaining_pcd = remaining_pcd.select_by_index(inliers, invert=True)
        
        if progress_callback:
            progress_callback(70, f"Trovati {len(planes)} piani. Clustering oggetti...")
        
        # Clustering oggetti
        if len(remaining_pcd.points) > 0:
            obj_points = np.asarray(remaining_pcd.points)
            
            clustering = DBSCAN(
                eps=self.dbscan_eps,
                min_samples=self.dbscan_min_samples
            ).fit(obj_points)
            
            labels = clustering.labels_
            n_clusters = len(set(labels)) - (1 if -1 in labels else 0)
        else:
            labels = np.array([])
            n_clusters = 0
        
        if progress_callback:
            progress_callback(90, f"Trovati {n_clusters} oggetti. Finalizzazione...")
        
        # Crea label per nuvola completa
        full_labels = self.assign_labels(points, pcd_down, planes, remaining_pcd, labels)
        
        # Salva LAS segmentato
        output_path = las_file_path.replace('.las', '_segmented.las')
        las_out = laspy.LasData(las.header)
        las_out.points = las.points
        
        try:
            las_out.add_extra_dim(laspy.ExtraBytesParams(name="segment_id", type=np.uint16))
            las_out.segment_id = full_labels.astype(np.uint16)
        except:
            las_out.classification = np.clip(full_labels, 0, 255).astype(np.uint8)
        
        las_out.write(output_path)
        
        if progress_callback:
            progress_callback(100, "Completato!")
        
        # Genera preview 3D
        preview_data = self.generate_preview(points, full_labels)
        
        return {
            'num_points': len(points),
            'num_planes': len(planes),
            'num_objects': n_clusters,
            'output_file': os.path.basename(output_path),
            'preview': preview_data
        }
    
    def assign_labels(self, original_points, processed_pcd, planes, objects_pcd, object_labels):
        """Assegna label ai punti originali"""
        labels = np.zeros(len(original_points), dtype=int)
        
        processed_points = np.asarray(processed_pcd.points)
        kdtree = o3d.geometry.KDTreeFlann(processed_pcd)
        
        # Mappa processed -> label
        point_to_label = {}
        
        # Piani
        current_label = 1
        for plane in planes:
            current_label += 1
        
        # Oggetti
        if len(objects_pcd.points) > 0:
            obj_points = np.asarray(objects_pcd.points)
            for i, point in enumerate(obj_points):
                label = object_labels[i]
                if label >= 0:
                    point_tuple = tuple(point)
                    point_to_label[point_tuple] = current_label + label
        
        # Assegna via nearest neighbor
        for i, orig_point in enumerate(original_points):
            [_, idx, _] = kdtree.search_knn_vector_3d(orig_point, 1)
            proc_point = tuple(processed_points[idx[0]])
            if proc_point in point_to_label:
                labels[i] = point_to_label[proc_point]
        
        return labels
    
    def generate_preview(self, points, labels, max_points=50000):
        """Genera dati per preview 3D (downsampled)"""
        
        # Sottocampiona per preview
        if len(points) > max_points:
            step = len(points) // max_points
            points = points[::step]
            labels = labels[::step]
        
        # Genera colori
        max_label = labels.max()
        colors = np.zeros((len(points), 3))
        
        np.random.seed(42)
        for label in range(1, max_label + 1):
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
    """Verifica che l'API sia attiva"""
    return jsonify({
        'status': 'ok',
        'timestamp': datetime.now().isoformat()
    })


@app.route('/api/segment', methods=['POST'])
def segment_cloud():
    """Endpoint principale per segmentazione"""
    
    # Verifica file
    if 'file' not in request.files:
        return jsonify({'error': 'Nessun file caricato'}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({'error': 'Nome file vuoto'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'Formato file non supportato. Usa .las o .laz'}), 400
    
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
        segmenter = PointCloudSegmenter(config)
        result = segmenter.process(input_path)
        
        # Prepara risposta
        result['job_id'] = job_id
        result['input_file'] = filename
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    
    finally:
        # Cleanup (opzionale - commentare per mantenere file)
        # if os.path.exists(input_path):
        #     os.remove(input_path)
        pass


@app.route('/api/download/<job_id>/<filename>', methods=['GET'])
def download_file(job_id, filename):
    """Download file segmentato"""
    
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{job_id}_{filename}")
    
    if not os.path.exists(file_path):
        return jsonify({'error': 'File non trovato'}), 404
    
    return send_file(file_path, as_attachment=True)


@app.route('/api/config/presets', methods=['GET'])
def get_presets():
    """Restituisce preset di configurazione"""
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
    # Sviluppo
    app.run(host='0.0.0.0', port=5000, debug=True)
    
    # Produzione - usa gunicorn:
    # gunicorn -w 4 -b 0.0.0.0:5000 app:app
