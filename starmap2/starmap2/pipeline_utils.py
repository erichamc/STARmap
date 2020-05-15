def to_dict(obj, skip_fields):
    skip_fields = set(skip_fields)
    skip_fields.add('_sa_instance_state')
    return {field: obj.__dict__[field] for field in obj.__dict__ if field not in skip_fields}


class CommonMetadata:
    def __init__(self, session_maker):
        self.session_maker = session_maker
        self.sess = None

    def __enter__(self):
        self.create_session()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            try:
                self.rollback()
            finally:
                self.remove()
        else:
            try:
                self.commit()
            except:
                self.rollback()
                raise
            finally:
                self.remove()

    def create_session(self):
        self.sess = self.session_maker()

    def commit(self):
        self.sess.commit()

    def rollback(self):
        self.sess.rollback()

    def remove(self):
        self.session_maker.remove()
        self.sess = None
