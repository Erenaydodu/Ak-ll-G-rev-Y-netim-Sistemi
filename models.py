from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from sqlalchemy.orm import relationship

db = SQLAlchemy()

# association table for task dependencies (task -> prerequisite)
task_dependencies = db.Table('task_dependencies',
    db.Column('task_id', db.Integer, db.ForeignKey('task.id'), primary_key=True),
    db.Column('prereq_id', db.Integer, db.ForeignKey('task.id'), primary_key=True)
)

class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    priority = db.Column(db.String(10), nullable=False, default='medium')  # low/medium/high
    estimated_hours = db.Column(db.Float, nullable=False, default=1.0)
    due_date = db.Column(db.DateTime, nullable=False)
    completed = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # relations: prerequisites are other tasks that must be finished before this task can start
    prerequisites = relationship(
        "Task",
        secondary=task_dependencies,
        primaryjoin=id==task_dependencies.c.task_id,
        secondaryjoin=id==task_dependencies.c.prereq_id,
        backref="dependents"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "description": self.description,
            "priority": self.priority,
            "estimated_hours": self.estimated_hours,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "completed": self.completed,
            "prerequisite_ids": [p.id for p in self.prerequisites]
        }

    @classmethod
    def from_dict(cls, data):
        due = data.get("due_date")
        if isinstance(due, str):
            from dateutil import parser
            due = parser.parse(due)
        t = cls(
            user_id = data["user_id"],
            title = data["title"],
            description = data.get("description"),
            priority = data.get("priority", "medium"),
            estimated_hours = float(data.get("estimated_hours", 1.0)),
            due_date = due,
            completed = bool(data.get("completed", False))
        )
        # handle prerequisites after add (caller should add and commit, then update prerequisites by ids if provided)
        prereq_ids = data.get("prerequisite_ids", [])
        if prereq_ids:
            # can't set relationship without session add; caller should handle linking after persist
            t._prereq_ids = prereq_ids
        return t

    def update_from_dict(self, data):
        from dateutil import parser
        if "title" in data: self.title = data["title"]
        if "description" in data: self.description = data["description"]
        if "priority" in data: self.priority = data["priority"]
        if "estimated_hours" in data: self.estimated_hours = float(data["estimated_hours"])
        if "due_date" in data:
            if isinstance(data["due_date"], str):
                self.due_date = parser.parse(data["due_date"])
            else:
                self.due_date = data["due_date"]
        if "completed" in data: self.completed = bool(data["completed"])
        if "prerequisite_ids" in data:
            # reset prerequisites
            self.prerequisites = []
            for pid in data["prerequisite_ids"]:
                p = Task.query.get(pid)
                if p:
                    self.prerequisites.append(p)