"""Routines for creating and using barcode to gene mapping."""
import csv
import io
import json


def barcode_to_gene_dict_from_schema(schema_file):
    """Create a dict from channel barcode string (e.g. '122031') to gene name, from schema.

    Args:
      schema_file: Filetype object (not filename) containing StarMap experiment schema.
    """
    schema = json.load(schema_file)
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
