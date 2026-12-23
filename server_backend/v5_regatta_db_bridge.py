import v5_auto_regatta
def populate_full_regatta_to_db(races_count=10):
    return v5_auto_regatta.start_background_regatta(races_count)
