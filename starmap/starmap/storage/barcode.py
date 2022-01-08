"""Routines for creating and using barcode to gene mapping."""


class BarcodeError(Exception):
    pass


def normalize_schema(raw_schema):
    schema = {
        "rounds": round_encoding(raw_schema),
        "meta": reformat_meta(raw_schema.get("meta", {})),
    }
    if "gene_to_barcode" in raw_schema["mappings"]:
        schema["barcode_map"] = barcode_to_gene_dict_from_mappings(
            raw_schema["mappings"]
        )
    return schema


def reformat_meta(meta):
    """Reformat metadata into standard naming, using empty string for missing info."""
    return {
        "lab": meta.get("lab", ""),
        "location": meta.get("location", meta.get("device", "")),
        "user": meta.get("user", meta.get("name", "")),
        "protocol": meta.get("protocol", meta.get("chemistry", "")),
        "project": meta.get("project", ""),
    }


def round_encoding(raw_schema):
    round_list = []

    # Unfortunate decision to have channels be a dictionary with another dictionary to determine its order.
    fluor_to_channel = raw_schema["mappings"]["fluor_to_channel"]
    expected_values = list(range(len(fluor_to_channel)))
    if expected_values != list(sorted(fluor_to_channel.values())):
        raise BarcodeError(
            "Schema fluor_to_channel mapping does not have contiguous channels"
        )

    # Unfortuante decision to have rounds be a dictionary, so do extra gymnastics.
    round_dct = raw_schema["rounds"]
    num_rounds = len(round_dct)
    for rnd in range(num_rounds):
        round_kind = "stain"
        channels = {}
        round_info = round_dct[str(rnd)]
        for fluorophore, encoding in round_info.items():
            # Unfortunate decision to have keys represent multiple kinds of items.  Skip reagent.
            if fluorophore == "reagent":
                continue

            if encoding == "combinatorial":
                round_kind = "combinatorial"

            channel = fluor_to_channel[fluorophore]
            channels[channel] = {
                "fluorophore": fluorophore,
                "encoding": encoding,
            }

        if len(channels) != len(fluor_to_channel):
            raise BarcodeError(f"Schema round {rnd} has incorrect number of channels")

        channels = [channels[c] for c in range(len(channels))]
        round_list.append({"kind": round_kind, "channels": channels})
    return round_list


def barcode_to_gene_dict_from_mappings(mappings):
    """Create a dict from channel barcode string (e.g. '122031') to gene name, from schema mappings.

    Args:
      mappings: Dictionary of dibase_to_fluor, fluor_to_channel, and gene_to_barcode dictionaries.
    """
    dibase_to_fluor = mappings["dibase_to_fluor"]
    fluor_to_channel = mappings["fluor_to_channel"]
    gene_to_letter_codes = mappings["gene_to_barcode"]

    try:
        dibase_to_chn = {
            db: fluor_to_channel[fluor] for db, fluor in dibase_to_fluor.items()
        }
    except KeyError as err:
        raise BarcodeError("Fluorophore missing in fluor_to_channel mapping") from err

    return barcode_to_gene_dict(dibase_to_chn, gene_to_letter_codes)


def barcode_to_gene_dict(dibase_to_chn, gene_to_letter_codes):
    """Create a dict from channel barcode string (e.g. '122031') to gene name.

    Parameters
    ----------
    dibase_to_chn: map from str->int
        two-letter base string to an integer channel number
    gene_to_letter_codes: dct from str->list of str
        gene name to letter encodings (e.g. ["CTGT", "CCAA"])
    """
    barcode_to_gene = {}
    for gene, letter_codes in gene_to_letter_codes.items():
        # Loop over a window of 2 bases in each letter_code, translating into a channel.
        barcode = []
        for letter_code in letter_codes:
            for idx in range(len(letter_code) - 1):
                barcode.append(dibase_to_chn[letter_code[idx : idx + 2]])
        barcode = tuple(barcode)

        # Catch errors in the upstream barcoding that could produce duplicate barcodes.
        if barcode in barcode_to_gene:
            orig_gene = barcode_to_gene[barcode]
            raise RuntimeError(
                f"Attemped to overwite existing channel-set {barcode}->{orig_gene} with gene {gene}"
            )

        barcode_to_gene[barcode] = gene
    return barcode_to_gene
