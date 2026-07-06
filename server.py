from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import os
import traceback
import math
from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.IFSelect import IFSelect_RetDone
from OCC.Core.gp import gp_Dir, gp_Pnt, gp_Ax2, gp_Trsf
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_EDGE, TopAbs_VERTEX
from OCC.Core.BRepAdaptor import BRepAdaptor_Curve
from OCC.Core.BRep import BRep_Tool
from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCC.Core.gp import gp_Trsf
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A3, landscape

app = Flask(__name__)
CORS(app)

UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def import_step(filepath):
    reader = STEPControl_Reader()
    status = reader.ReadFile(filepath)
    if status == IFSelect_RetDone:
        reader.TransferRoot()
        shape = reader.OneShape()
        print(f"✅ Successfully imported: {filepath}")
        return shape
    raise Exception("Failed to read STEP file")

def get_edges_from_shape(shape):
    """Extract all edges from shape as 3D points"""
    edges = []
    explorer = TopExp_Explorer(shape, TopAbs_EDGE)
    while explorer.More():
        edge = explorer.Current()
        try:
            curve = BRepAdaptor_Curve(edge)
            first = curve.FirstParameter()
            last = curve.LastParameter()
            points = []
            for i in range(21):
                t = first + (last - first) * (i / 20)
                p = curve.Value(t)
                points.append([p.X(), p.Y(), p.Z()])
            if len(points) >= 2:
                edges.append(points)
        except:
            pass
        explorer.Next()
    return edges

def project_edges(edges, view_direction):
    """Project 3D edges to 2D based on view direction"""
    projected_edges = []
    
    # Define projection based on view
    if view_direction == 'FRONT':
        # Project to XY plane (Z is depth)
        for edge in edges:
            proj = [[p[0], p[1]] for p in edge]
            projected_edges.append(proj)
    elif view_direction == 'TOP':
        # Project to XZ plane (Y is depth)
        for edge in edges:
            proj = [[p[0], p[2]] for p in edge]
            projected_edges.append(proj)
    elif view_direction == 'RIGHT':
        # Project to ZY plane (X is depth)
        for edge in edges:
            proj = [[p[2], p[1]] for p in edge]
            projected_edges.append(proj)
    elif view_direction == 'ISOMETRIC':
        # Simple isometric projection
        for edge in edges:
            proj = []
            for p in edge:
                x = (p[0] - p[2]) * 0.866
                y = (p[1] + (p[0] + p[2]) * 0.5)
                proj.append([x, y])
            projected_edges.append(proj)
    
    return projected_edges

def generate_pdf(edges, filename, title="View"):
    if not edges:
        print(f"⚠️ No edges for {filename}")
        return filename
    
    # Flatten all points for scaling
    all_pts = []
    for edge in edges:
        all_pts.extend(edge)
    
    if not all_pts:
        return filename
    
    c = canvas.Canvas(filename, pagesize=landscape(A3))
    w, h = landscape(A3)
    
    # Calculate bounds
    min_x = min(p[0] for p in all_pts)
    max_x = max(p[0] for p in all_pts)
    min_y = min(p[1] for p in all_pts)
    max_y = max(p[1] for p in all_pts)
    
    rx = max_x - min_x if max_x - min_x > 0 else 1
    ry = max_y - min_y if max_y - min_y > 0 else 1
    margin = 40
    
    # Calculate scale and offset
    scale = min((w - 2*margin)/rx, (h - 2*margin)/ry) * 0.9
    ox = (w - rx*scale)/2 - min_x*scale
    oy = (h - ry*scale)/2 - min_y*scale
    
    # Draw title
    c.setFont("Helvetica-Bold", 16)
    c.drawString(margin, h - 30, title)
    
    # Draw edges
    c.setStrokeColorRGB(0, 0, 0)
    c.setLineWidth(1.5)
    
    for edge in edges:
        if len(edge) < 2:
            continue
        for i in range(len(edge)-1):
            x1 = ox + edge[i][0] * scale
            y1 = oy + edge[i][1] * scale
            x2 = ox + edge[i+1][0] * scale
            y2 = oy + edge[i+1][1] * scale
            c.line(x1, y1, x2, y2)
    
    # Draw border
    c.setStrokeColorRGB(0.8, 0.8, 0.8)
    c.setLineWidth(0.5)
    c.rect(margin, margin, w - 2*margin, h - 2*margin - 20)
    
    c.save()
    print(f"📄 PDF exported: {filename}")
    return filename

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    filepath = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(filepath)
    try:
        print(f"\n📁 Processing: {file.filename}")
        shape = import_step(filepath)
        
        # Extract all edges from the shape
        all_edges = get_edges_from_shape(shape)
        print(f"  Extracted {len(all_edges)} edges from model")
        
        # Generate views
        views = ['FRONT', 'TOP', 'RIGHT', 'ISOMETRIC']
        result = {}
        
        for view in views:
            print(f"  📐 {view} view...")
            projected = project_edges(all_edges, view)
            result[view] = projected
            print(f"     {len(projected)} edges projected")
        
        # Generate PDFs
        pdf_files = {}
        view_names = {'FRONT': 'Front View', 'TOP': 'Top View', 'RIGHT': 'Right View', 'ISOMETRIC': 'Isometric View'}
        
        for name, edges in result.items():
            pdf_name = f"{os.path.splitext(file.filename)[0]}_{name}.pdf"
            pdf_path = os.path.join(UPLOAD_FOLDER, pdf_name)
            generate_pdf(edges, pdf_path, view_names.get(name, name))
            pdf_files[name] = pdf_name
        
        print(f"✅ Complete! {len(pdf_files)} PDFs generated\n")
        return jsonify({
            'success': True, 
            'message': 'Views generated successfully', 
            'views': result, 
            'pdfs': pdf_files, 
            'filename': file.filename
        })
        
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/download/<filename>')
def download_file(filename):
    return send_file(os.path.join(UPLOAD_FOLDER, filename), as_attachment=True)

@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'healthy', 'message': 'Server is running'})

if __name__ == '__main__':
    print("=" * 60)
    print("🚀 CAD to 2D Drawing Server (Simplified)")
    print("=" * 60)
    print(f"📁 Upload folder: {os.path.abspath(UPLOAD_FOLDER)}")
    print("🌐 Server running on http://localhost:5000")
    print("=" * 60)
    app.run(debug=True, host='0.0.0.0', port=5000)