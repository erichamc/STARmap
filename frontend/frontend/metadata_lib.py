import ast
import multidict
import re


SECTION_RE = re.compile(r'\s*\[(.*)\]')
KV_RE = re.compile(r'^(.*)=(.*)$')
FV_RE = re.compile(r'^{DisplayName=(.*), Value=(.*)}$')


class MetadataParsingError(Exception):
    pass


def parse(metadata_string):
    root = Node('[root]')
    root.add_children([Node(line) for line in metadata_string.splitlines() if line.strip()])
    return root.as_dict()[1]


class Node:
    def __init__(self, indented_line):
        self.children = []
        self.level = len(indented_line) - len(indented_line.lstrip())
        self.text = indented_line.strip()

    def add_children(self, nodes):
        childlevel = nodes[0].level
        while nodes:
            node = nodes.pop(0)
            if node.level == childlevel: # add node as a child
                self.children.append(node)
            elif node.level > childlevel: # add nodes as grandchildren of the last child
                nodes.insert(0,node)
                self.children[-1].add_children(nodes)
            elif node.level <= self.level: # this node is a sibling, no more children
                nodes.insert(0,node)
                return

    def as_dict(self):
        match = SECTION_RE.match(self.text)
        if match:
            section = match.group(1)
            return (section, multidict.MultiDict([node.as_dict() for node in self.children]))
        match = FV_RE.match(self.text)
        if match:
            k, v = match.groups()
            return k, parse_val(v)
        match = KV_RE.match(self.text)
        if match:
            k, v = match.groups()
            return k, parse_val(v)
        raise MetadataParsingError('Cannot parse line: ' + self.text)


def parse_val(val):
    try:
        val = ast.literal_eval(val)
    except (ValueError, SyntaxError):
        pass
    return val
