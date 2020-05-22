"""Routines for creating and using barcode to gene mapping."""
import csv
import io


class BarcodeError(Exception):
    pass


def normalize_schema(raw_schema, wavelengths_nm=[775, 617, 665, 617]):
    rounds = encoding_from_schema(raw_schema, wavelengths_nm)

    has_combinatorial = False
    for rnd in rounds:
        if rnd['kind'] == 'combinatorial':
            has_combinatorial = True
            break

    schema = {'meta': raw_schema.get('meta'), 'rounds': rounds}
    if has_combinatorial:
        schema['barcode_map'] = barcode_to_gene_dict_from_schema(raw_schema)
    return schema


def encoding_from_schema(raw_schema, wavelengths_nm):
    round_list = []

    num_rounds = len(raw_schema['rounds'])
    for rnd in range(num_rounds):
        round_info = raw_schema['rounds'][str(rnd)]

        schema_round = {'kind': round_info['type'], 'channels': []}

        for channel, channel_info in enumerate(round_info['encoding']):
            channel_kind = channel_info['type']
            schema_channel = {'kind': channel_kind}

            if channel_kind == 'barcode':
                schema_channel['wavelength_nm'] = wavelengths_nm[channel]
            elif channel_kind == 'gene':
                schema_channel['encoding'] = channel_info['gene_name']
            elif channel_kind == 'stain':
                schema_channel['encoding'] = channel_info['dye']
            else:
                raise BarcodeError('Unknown channel kind: %s' % channel_kind)

            schema_round['channels'].append(schema_channel)
        round_list.append(schema_round)
    return round_list


def barcode_to_gene_dict_from_schema(schema):
    """Create a dict from channel barcode string (e.g. '122031') to gene name, from schema dictionary.

    Args:
      schema_file: Filetype object (not filename) containing StarMap experiment schema.
    """
    if 'channel_map' not in schema or 'barcodes' not in schema:
        raise BarcodeError('Schema is missing combinatorial lookup tables')

    dibase_to_chn = schema['channel_map']['combinatorial']['colormap']

    # Barcodes are read out reversed, compared to schema.
    # Letter codes in schema are missing initial and final 'C' base.
    gene_to_letter_code = [(row['Gene'], 'C' + row['Barcode'][::-1] + 'C')
                           for row in csv.DictReader(io.StringIO(''.join(schema['barcodes'])))]
    return barcode_to_gene_dict(dibase_to_chn, gene_to_letter_code)


def barcode_to_gene_dict(dibase_to_chn, gene_to_letter_code):
    """Create a dict from channel barcode string (e.g. '122031') to gene name.

    Args:
      dibase_to_chn: map from two-letter base string to an integer channel number.
      gene_to_letter_code: map from gene name to letter encoding (e.g. 'CACGCAC')

    """
    barcode_to_gene = {}
    for gene, letter_code in gene_to_letter_code:
        # Loop over a window of 2 bases in letter_code, translating into a channel.
        barcode = []
        for idx in range(len(letter_code) - 1):
            barcode.append(dibase_to_chn[letter_code[idx:idx + 2]])
        barcode = ''.join(str(c) for c in barcode)

        if barcode in barcode_to_gene:  # Catch errors in the upstream barcoding that could produce duplicate barcodes.
            orig_gene = barcode_to_gene[barcode]
            raise RuntimeError(f'Attemped to overwite existing channel-set {barcode}->{orig_gene} with gene {gene}')

        barcode_to_gene[barcode] = gene
    return barcode_to_gene
