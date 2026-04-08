class Command:
    def __init__(self, do, undo, description=""):
        self.do = do
        self.undo = undo
        self.description = description
