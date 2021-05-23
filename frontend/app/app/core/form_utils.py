"""Helper fields and validators for StarMap forms."""
import csv
import io

from wtforms import Field
from wtforms.validators import ValidationError
from wtforms.widgets import TextInput


class IntTupleField(Field):
    """Form field storing data as a tuple of integers.  Parses string 'None' as a python None value."""

    widget = TextInput()

    def _value(self):
        if self.data:
            return ",".join(str(d) for d in self.data)
        return ""

    def process_formdata(self, valuelist):
        if valuelist:
            self.data = tuple(int_or_none(v) for v in valuelist[0].split(","))


def int_or_none(value):
    """Convert to int, handling 'None' string as python None value."""
    if value == "None":
        return None
    return int(value)


class TupleSize:
    """Form validator which requires tuple of an exact size."""

    def __init__(self, size):
        self.size = size
        self.size_message = f"Must be length {size}"

    def __call__(self, unused_form, field):
        if not isinstance(field.data, tuple):
            raise ValidationError("Must be a tuple")
        if len(field.data) != self.size:
            raise ValidationError(self.size_message)


# Use csv module to correctly handle things like quoting.
class StringTupleField(Field):
    """Form field that handles comma-separated lists of strings."""

    widget = TextInput()

    def _value(self):
        if self.data:
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(self.data)
            return output.getvalue().strip()
        return ""

    def process_formdata(self, valuelist):
        if valuelist:
            reader = csv.reader([valuelist[0]])
            self.data = tuple(x.strip() for x in list(reader)[0])
