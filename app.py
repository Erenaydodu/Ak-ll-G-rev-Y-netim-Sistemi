from flask import Flask, request, jsonify, render_template
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import and_
from datetime import datetime
import os
import sys
from dateutil import parser as dateparser

from models import db, Task, task_dependencies
from ai_engine import analyze_tasks_and_suggest, log_ai_decision

app = Flask(__name__)
basedir = os.path.abspath(os.path.dirname(__file__))
db_path = os.path.join(basedir, 'app.db')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + db_path
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

@app.cli.command("initdb")
def initdb_command():
    with app.app_context():
        db.create_all()
    print("Initialized the database.")

@app.route('/')
def index():
    return render_template('index.html')

# Tasks endpoints
@app.route('/api/tasks', methods=['GET', 'POST'])
def tasks():
    if request.method == 'GET':
        user_id = request.args.get('user_id', type=int)
        if user_id is None:
            return jsonify({"error": "user_id query parameter required"}), 400
        tasks = Task.query.filter_by(user_id=user_id).all()
        return jsonify([t.to_dict() for t in tasks])
    else:
        data = request.json
        try:
            t = Task.from_dict(data)
            db.session.add(t)
            db.session.commit()
            return jsonify(t.to_dict()), 201
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 400

@app.route('/api/tasks/<int:task_id>', methods=['GET','PUT','DELETE'])
def task_detail(task_id):
    t = Task.query.get_or_404(task_id)
    if request.method == 'GET':
        return jsonify(t.to_dict())
    if request.method == 'DELETE':
        db.session.delete(t)
        db.session.commit()
        return jsonify({"status": "deleted"})
    if request.method == 'PUT':
        data = request.json
        try:
            t.update_from_dict(data)
            db.session.commit()
            return jsonify(t.to_dict())
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 400

# Analysis endpoint
@app.route('/api/analysis', methods=['POST'])
def analysis():
    req = request.json or {}
    user_id = req.get('user_id')
    if user_id is None:
        return jsonify({"error": "user_id required"}), 400
    tasks = Task.query.filter_by(user_id=user_id).all()
    tasks_data = [t.to_dict() for t in tasks]
    analysis_result = analyze_tasks_and_suggest(tasks_data)
    # log decision(s)
    log_entry = {
        "user_id": user_id,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "analysis_result": analysis_result
    }
    log_ai_decision(log_entry)
    return jsonify(analysis_result)

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'initdb':
        with app.app_context():
            db.create_all()
            print("DB created")
    else:
        app.run(debug=True)