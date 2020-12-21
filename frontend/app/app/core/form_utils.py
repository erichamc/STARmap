"""Helper fields and validators for StarMap forms."""

from wtforms import Field
from wtforms.validators import ValidationError
from wtforms.widgets import TextInput


class TupleField(Field):
    widget = TextInput()

    def _value(self):
        if self.data:
            return ', '.join(str(d) for d in self.data)
        return ''

    def process_formdata(self, valuelist):
        if valuelist:
            self.data = tuple(int_or_none(v) for v in valuelist[0].split(','))


def int_or_none(value):
    if value == 'None':
        return None
    return int(value)


class TupleSize:
    def __init__(self, size):
        self.size = size
        self.size_message = f'Must be length {size}'

    def __call__(self, unused_form, field):
        if not isinstance(field.data, tuple):
            raise ValidationError('Must be a tuple')
        if len(field.data) != self.size:
            raise ValidationError(self.size_message)
