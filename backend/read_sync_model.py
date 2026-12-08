import os
backend = r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend'
with open(os.path.join(backend, 'app/database/models/sync_state_model.py'), 'r') as f:
    print(f.read())
