"""Parser for the metadata file that the microscope writes out."""

import argparse
import json
import re


def convert(val):
    """Convert certain string values to bool, int, or float."""
    if val == 'True':
        return True
    elif val == 'False':
        return False
    try:
        return int(val)
    except ValueError:
        pass
    try:
        return float(val)
    except ValueError:
        pass
    return val


def main(prefix, do_display_name):
    """Parse unusable {prefix}_metadata.txt and write out usable {prefix}_metadata.json."""
    basename = prefix + '_metadata'
    with open(basename + '.txt') as metadata_file:
        curr_indent = 0
        metadata = {}
        dct_stack = [metadata]

        for line in metadata_file.readlines():
            line = line.rstrip('\n')

            len_total = len(line)
            data = line.lstrip('\t')
            indent = len_total - len(data)

            if indent > curr_indent:
                raise RuntimeError('Problem: %s' % data)

            if indent < curr_indent:
                for _ in range(curr_indent - indent):
                    dct_stack.pop()
                curr_indent = indent

            if data.startswith('['):
                key = data[1:-1]
                while key in dct_stack[-1]:
                    key = key + 'x'
                dct_stack[-1][key] = {}
                dct_stack.append(dct_stack[-1][key])
                curr_indent += 1
            elif data.startswith('{'):
                if do_display_name:
                    match = re.match('^{DisplayName=(.*), Value=(.*)}$', data)
                    key, value = match.groups()
                    if 'DisplayName' not in dct_stack[-1]:
                        dct_stack[-1]['DisplayName'] = {}
                    while key in dct_stack[-1]['DisplayName']:
                        key += 'x'
                    dct_stack[-1]['DisplayName'][key] = convert(value)
            else:
                index = data.find('=')
                key = data[:index]
                value = data[index + 1:]
                dct_stack[-1][key] = convert(value)

    with open(basename + '.json', 'w') as json_file:
        json.dump(metadata, json_file, indent=4, sort_keys=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--prefix', type=str, help='Prefix (include directory) of dataset.')
    parser.add_argument('--do_display_name',
                        action='store_true',
                        help='If true, include gobs of DisplayName key/values')
    args = parser.parse_args()
    main(args.prefix, args.do_display_name)
