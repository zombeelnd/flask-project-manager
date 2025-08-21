from flask import Flask, request, jsonify, render_template_string, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager, jwt_required, create_access_token, get_jwt_identity
from datetime import datetime
import re  # For simple "AI" categorization

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///app.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JWT_SECRET_KEY'] = 'super-secret-key'  # Change in production
db = SQLAlchemy(app)
jwt = JWTManager(app)

# Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)  # In production, hash passwords
    email = db.Column(db.String(100), unique=True, nullable=False)

class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    creator_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

class Issue(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(50), default='Open')  # Open, In Progress, Resolved, Closed
    priority = db.Column(db.String(50), default='Normal')  # Low, Normal, High
    category = db.Column(db.String(100))  # Auto-categorized
    assignee_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    issue_id = db.Column(db.Integer, db.ForeignKey('issue.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

db.create_all()

# Simple "AI" categorization (keyword-based; extend with ML)
def categorize_issue(description):
    if re.search(r'\bbug|error|fix\b', description, re.I):
        return 'Bug'
    elif re.search(r'\bfeature|add|new\b', description, re.I):
        return 'Feature'
    elif re.search(r'\bimprove|optimize|refactor\b', description, re.I):
        return 'Improvement'
    return 'Task'

# Routes
@app.route('/')
def index():
    return render_template_string('''
        <html>
        <head><title>Advanced Project Manager</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet"></head>
        <body class="container mt-5">
            <h1>Welcome to Advanced Project Manager</h1>
            <p><a href="/register">Register</a> | <a href="/login">Login</a> | <a href="/projects">Projects</a></p>
        </body></html>
    ''')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        data = request.json
        if User.query.filter_by(username=data['username']).first():
            return jsonify({'error': 'User exists'}), 400
        user = User(username=data['username'], password=data['password'], email=data['email'])
        db.session.add(user)
        db.session.commit()
        return jsonify({'message': 'Registered'})
    return render_template_string('''
        <form method="post" action="/register">
            Username: <input name="username"><br>
            Password: <input type="password" name="password"><br>
            Email: <input name="email"><br>
            <button type="submit">Register</button>
        </form>
    ''')

@app.route('/login', methods=['POST'])
def login():
    data = request.json
    user = User.query.filter_by(username=data['username']).first()
    if user and user.password == data['password']:  # Hash in production
        token = create_access_token(identity=user.id)
        return jsonify({'token': token})
    return jsonify({'error': 'Invalid credentials'}), 401

@app.route('/projects', methods=['GET', 'POST'])
@jwt_required()
def projects():
    user_id = get_jwt_identity()
    if request.method == 'POST':
        data = request.json
        project = Project(name=data['name'], description=data['description'], creator_id=user_id)
        db.session.add(project)
        db.session.commit()
        return jsonify({'message': 'Project created'})
    projects = Project.query.all()
    return jsonify([{'id': p.id, 'name': p.name} for p in projects])

@app.route('/issues/<int:project_id>', methods=['GET', 'POST'])
@jwt_required()
def issues(project_id):
    if request.method == 'POST':
        data = request.json
        description = data['description']
        category = categorize_issue(description)  # Advanced feature: Auto-categorize
        issue = Issue(title=data['title'], description=description, category=category, assignee_id=data.get('assignee_id'), project_id=project_id)
        db.session.add(issue)
        db.session.commit()
        # Simulate notification (advanced: email reminder)
        print(f"Notification: New issue #{issue.id} assigned to {issue.assignee_id}")
        return jsonify({'message': 'Issue created'})
    issues = Issue.query.filter_by(project_id=project_id).all()
    return jsonify([{'id': i.id, 'title': i.title, 'status': i.status, 'category': i.category} for i in issues])

@app.route('/issue/<int:issue_id>', methods=['GET', 'PUT'])
@jwt_required()
def issue(issue_id):
    issue = Issue.query.get(issue_id)
    if not issue:
        return jsonify({'error': 'Issue not found'}), 404
    if request.method == 'PUT':
        data = request.json
        issue.status = data.get('status', issue.status)
        db.session.commit()
        return jsonify({'message': 'Issue updated'})
    return jsonify({'title': issue.title, 'description': issue.description, 'status': issue.status})

@app.route('/search', methods=['GET'])
@jwt_required()
def search():
    query = request.args.get('q')
    issues = Issue.query.filter(Issue.title.ilike(f'%{query}%') | Issue.description.ilike(f'%{query}%')).all()
    return jsonify([{'id': i.id, 'title': i.title} for i in issues])

if __name__ == '__main__':
    app.run(debug=True)