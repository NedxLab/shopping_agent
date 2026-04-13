from app.models.user import User

class AgentContext:
    def __init__(self, user: User, history: list, preferences: dict, current_message: str):
        self.user = user
        self.history = history
        self.preferences = preferences
        self.current_message = current_message
