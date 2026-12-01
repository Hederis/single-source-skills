"""
Reference implementation: auto-tagging algorithm for book manuscripts.

Analyzes paragraph style attributes extracted from DOCX conversion to assign
Hederis type identifiers (data-hederis-type) to HTML elements.
"""

import operator
import random
import re
import string

from lxml import etree


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

def get_text_only(node):
    """Yield direct text of a node and its descendants, excluding tail text."""
    if node.text:
        yield node.text
    for child in node:
        yield from get_text_only(child)


def get_all_text(node):
    """Yield all text in a node including tail text of child elements."""
    if node.text:
        yield node.text
    for child in node:
        yield from get_all_text(child)
    if node.tail:
        yield node.tail


def generate_id(node):
    """Return the element's existing id, or generate a new unique one."""
    existing = node.get("id")
    if existing is not None:
        return existing
    return "p" + "".join(random.choices(string.ascii_letters + string.digits, k=8))


# ---------------------------------------------------------------------------
# Style mapping (for pre-mapped publisher styles)
# ---------------------------------------------------------------------------

def open_wrapper(element_type):
    """Create a wrapper-open marker element and return it with its pair id."""
    el = etree.Element("p")
    pair_id = generate_id(el)
    el.set("data-hederis-type", element_type + "start")
    el.set("class", element_type + "start")
    el.set("id", pair_id)
    el.set("data-pairid", pair_id)
    return el, pair_id


def close_wrapper(element_type, pair_id):
    """Create a wrapper-close marker element."""
    el = etree.Element("p")
    el.set("data-hederis-type", element_type + "end")
    el.set("class", element_type + "end")
    el.set("id", generate_id(el))
    el.set("data-pairid", pair_id)
    return el


def map_src_styles(root, style_map):
    """Apply pre-defined publisher style mappings to paragraphs with data-src-style."""
    curr_wrapper = None
    curr_section = None
    curr_pair_id = None

    for para in root.findall(".//p[@data-src-style]"):
        cls = para.get("class", "")
        already_tagged = (
            para.get("data-tag-display") is None
            and re.match(r"^h(sec|wpr|blk|span)\S+", cls)
        )
        if already_tagged:
            para.set("data-hederis-type", cls)
            continue

        src_style = para.get("data-src-style")
        paragraphs = style_map.get("paragraphs", {})
        if src_style not in paragraphs:
            para.set("data-hederis-type", "hblkp")
            continue

        mapping = paragraphs[src_style]
        para.set("data-hederis-type", mapping["hed_style"])
        parent = para.getparent()

        if mapping["section"] != "none" and mapping["section"] != curr_section:
            sect = etree.Element("p")
            sect.set("data-hederis-type", mapping["section"])
            sect.set("class", mapping["section"])
            sect.set("id", generate_id(sect))
            parent.insert(parent.index(para), sect)
            curr_section = mapping["section"]

        if mapping["wrapper"] != "none" and mapping["wrapper"] != curr_wrapper:
            if curr_wrapper is not None:
                parent.insert(parent.index(para), close_wrapper(curr_wrapper, curr_pair_id))
            wrapper_el, curr_pair_id = open_wrapper(mapping["wrapper"])
            parent.insert(parent.index(para), wrapper_el)
            curr_wrapper = mapping["wrapper"]
        elif mapping["wrapper"] == "none" and curr_wrapper is not None:
            parent.insert(parent.index(para), close_wrapper(curr_wrapper, curr_pair_id))
            curr_wrapper = None
            curr_pair_id = None

    return root


# ---------------------------------------------------------------------------
# Style profile parsing
# ---------------------------------------------------------------------------

def extract_style_dict(style_profile):
    """Parse a semicolon-delimited style profile string into a dict."""
    styles = {}
    for style in style_profile.split(";"):
        key, _, val = style.partition(":")
        if key == 'data-ppr-ind':
            if m := re.search(r"right\d+", val):
                styles['indr'] = m.group(0)
            if m := re.search(r"left\d+", val):
                styles['indl'] = m.group(0)
        elif key == 'data-ppr-spacing':
            if m := re.search(r"before\d+", val):
                styles['topmargin'] = m.group(0)
            if m := re.search(r"after\d+", val):
                styles['bottommargin'] = m.group(0)
        else:
            styles[key] = val

    defaults = {
        'data-rpr-i':    'false',
        'data-rpr-b':    'false',
        'data-rpr-sz':   '12',
        'data-ppr-jc':   'auto',
        'indr':          'None',
        'indl':          'None',
        'bottommargin':  'auto',
        'topmargin':     'auto',
        'data-ppr-shd':  'none',
    }
    for key, default in defaults.items():
        styles.setdefault(key, default)
    return styles


# ---------------------------------------------------------------------------
# Heading hierarchy detection
# ---------------------------------------------------------------------------

def get_max_key(counts):
    """Return the key with the highest count in a frequency dict."""
    return max(counts, key=counts.get)


def process_sizes(size_counts):
    """
    Identify heading sizes from a frequency dict of {size: count}.

    Returns a list of [level_name, size] pairs ordered from largest to smallest.
    """
    heading_levels = [
        ['booktitle',    None],
        ['chaptitle',    None],
        ['subtitle',     None],
        ['wrappertitle', None],
        ['subheading',   None],
        ['quote',        None],
    ]
    sorted_sizes = sorted(size_counts.items(), key=operator.itemgetter(0), reverse=True)
    body_size = get_max_key(size_counts)

    counter = 0
    for size, count in sorted_sizes:
        if float(size) > float(body_size):
            if counter == 0 and count >= 3:
                counter += 1
            if counter < len(heading_levels) and heading_levels[counter][1] is None:
                heading_levels[counter][1] = size
            counter += 1

    fallback = sorted_sizes[-2][0] if len(sorted_sizes) > 1 else sorted_sizes[0][0]
    for level in heading_levels:
        if level[1] is None:
            level[1] = fallback
    return heading_levels


# ---------------------------------------------------------------------------
# Ranking
# ---------------------------------------------------------------------------

def text_ranking(text, char_count):
    """
    Assign weights based on paragraph text content.

    Heuristically detects salutations, datelines, addresses, etc.
    """
    weights = {
        'hblknumber':    0,
        'hblkdateline':  0,
        'hblksalutation': 0,
        'hblkimg':       0,
        'hblkaddress':   0,
        'hblkclosing':   0,
        'hblkpostscript': 0,
        'hblkchaptitle': 0,
    }
    text_lower = text.lower()
    months = r'(january|february|march|april|may|june|july|august|september|october|november|december)'

    if re.match(r'^[Dd]ear', text) and char_count < 50:
        weights['hblksalutation'] += 1
    if re.search(months, text_lower) and char_count < 50:
        weights['hblkdateline'] += 1
    if re.match(r'^\d+.*(st|street|ave|avenue|blvd|boulevard|lane|ln)\.?$', text_lower) and char_count < 50:
        weights['hblkaddress'] += 1
    if re.match(r'^sincerely', text_lower) and char_count < 30:
        weights['hblkclosing'] += 1
    if re.match(r'^p\.s\.', text_lower):
        weights['hblkpostscript'] += 1
    if re.match(r'^[tT]able [oO]f [cC]ontents$', text):
        weights['hblkchaptitle'] += 1
    return weights


def create_ranking(style_dict, text, headings, prev_rank, char_count,
                   master_dict, counter, is_first_para, titled, title_text):
    """
    Score a paragraph against possible Hederis types.

    Returns a dict of candidate type names (all with value 0) for the
    types that scored highest, or {'hblkp': 0} as a fallback.
    """
    weights = {
        'booktitle': 0, 'chaptitle': 0, 'hblknumber': 0, 'subtitle': 0,
        'wrappertitle': 0, 'subheading': 0, 'hblkau': 0,
        'hblktitlepageimprint': 0, 'quote': 0, 'extract': 0, 'code': 0,
        'verse': 0, 'separator': 0, 'spacebreak': 0, 'footnote': 0,
        'epigraph': 0, 'plaintext': 0,
    }
    heading_keys = ('booktitle', 'chaptitle', 'subtitle', 'wrappertitle', 'subheading')

    for attr, val in style_dict.items():
        if attr not in master_dict:
            continue
        body_val = get_max_key(master_dict[attr])
        numeric_val = float(val) if attr == 'data-rpr-sz' else val
        numeric_body = float(body_val) if attr == 'data-rpr-sz' else body_val

        if numeric_val == numeric_body:
            continue

        if attr == 'class':
            normalized = re.sub(r'[^a-zA-Z0-9]', '', val).lower()
            if 'heading1' in normalized:
                weights['booktitle'] += 2
                weights['chaptitle'] += 2
            elif 'heading2' in normalized:
                weights['chaptitle'] += 2
                weights['subtitle'] += 2
            elif 'heading3' in normalized:
                weights['chaptitle'] += 1
                weights['subtitle'] += 1
                weights['wrappertitle'] += 1
                weights['subheading'] += 1
            elif 'head' in normalized:
                weights['chaptitle'] += 1
                weights['wrappertitle'] += 1
                weights['subheading'] += 1
            elif 'chaptertitle' in normalized:
                weights['chaptitle'] += 5
            elif 'subtitle' in normalized:
                weights['subtitle'] += 4
            elif 'byline' in normalized or 'author' in normalized:
                weights['hblkau'] += 5
            elif 'imprint' in normalized:
                weights['hblktitlepageimprint'] += 5
            elif 'footnotetext' in normalized:
                weights['footnote'] += 5
            elif 'epigraph' in normalized:
                weights['epigraph'] += 5
            elif 'plaintext' in normalized or 'tocentry' in normalized:
                weights['plaintext'] += 5

        elif attr == 'data-rpr-sz':
            matched = False
            for level_name, level_size in headings:
                if val == level_size:
                    weights[level_name] += 1
                    matched = True
            if not matched:
                for key in heading_keys:
                    weights[key] -= 1

        elif attr == 'data-rpr-i':
            weights['quote'] += 1

        elif attr == 'data-rpr-b':
            for key in heading_keys:
                weights[key] += 1

        elif attr == 'data-ppr-shd':
            if char_count > 50:
                weights['extract'] += 1
            else:
                for key in heading_keys:
                    weights[key] += 1

        elif attr == 'data-ppr-jc':
            if char_count < 50:
                for key in (*heading_keys, 'quote'):
                    weights[key] += 1
            else:
                weights['quote'] += 1
                weights['extract'] += 1

    # Adjust based on previous element type
    if re.match(r"^hsec\S+", prev_rank):
        weights['booktitle'] += 1
        weights['chaptitle'] += 1
    elif prev_rank == 'booktitle':
        weights['subtitle'] += 2
        weights['chaptitle'] -= 2
        weights['wrappertitle'] -= 2
        weights['subheading'] -= 1
        weights['hblkau'] += 2
    elif prev_rank == 'chaptitle':
        weights['subtitle'] += 1
        weights['booktitle'] -= 1
    elif prev_rank == 'subtitle':
        weights['hblkau'] += 1
        weights['subtitle'] += 1
        weights['plaintext'] += 1
        for key in ('booktitle', 'chaptitle', 'wrappertitle', 'subheading'):
            weights[key] -= 1
    elif prev_rank == 'hblkau':
        weights['hblkau'] += 1
        weights['subtitle'] += 1
        weights['plaintext'] += 1
        for key in ('booktitle', 'chaptitle', 'wrappertitle', 'subheading', 'quote'):
            weights[key] -= 1
    elif prev_rank == 'separator':
        weights['plaintext'] += 1
        weights['quote'] += 1
    else:
        weights['subtitle'] -= 1

    # Adjust based on character count
    all_text_keys = ('hblkau', 'subtitle', 'booktitle', 'chaptitle', 'wrappertitle',
                     'subheading', 'quote', 'extract', 'code', 'verse')
    if char_count == 0 and prev_rank == 'quote':
        weights['separator'] += 1
    elif char_count == 0:
        for key in all_text_keys:
            weights[key] -= 5
    elif char_count < 5 and not re.search(r'[a-zA-Z0-9]', text):
        for key in all_text_keys:
            weights[key] -= 1
        weights['spacebreak'] += 3
    elif char_count > 60:
        for key in (*heading_keys, 'hblkau'):
            weights[key] -= 1

    if re.match(r'^[Cc]hapter \d+$', text):
        weights['hblknumber'] += 2
    if is_first_para:
        weights['booktitle'] += 2
    if titled and text.lower() != title_text:
        weights['booktitle'] -= 2
    else:
        weights['booktitle'] += 1

    max_weight = get_max_key(weights)
    if weights[max_weight] > 0:
        return {k: 0 for k, v in weights.items() if v == weights[max_weight]}
    return {'hblkp': 0}


# ---------------------------------------------------------------------------
# Tag resolution
# ---------------------------------------------------------------------------

# Priority-ordered list of (rank_key, (block_type, suggested_parent))
_RANK_TO_TAG = [
    ('plaintext',            ('hblkp',                None)),
    ('epigraph',             ('hblkp',                'hwprepi')),
    ('chaptitle',            ('hblkchaptitle',         None)),
    ('hblknumber',           ('hblknumber',            None)),
    ('wrappertitle',         ('hblktitle',             'hwprbox')),
    ('subheading',           ('hblksubhead',           None)),
    ('subtitle',             ('hblksubtitle',          None)),
    ('quote',                ('hblkquote',             'hwprext')),
    ('verse',                ('hblkv',                 'hwprpoetry')),
    ('hblkau',               ('hblkau',                None)),
    ('hblktitlepageimprint', ('hblktitlepageimprint',  None)),
    ('separator',            ('hblkseparator',         None)),
    ('spacebreak',           ('hblklinespace',         None)),
    ('footnote',             ('hblkfootnote',          None)),
    ('booktitle',            ('hblkchaptitle',         'hsectitlepage')),
]


def resolve_tag(candidates):
    """
    Choose a block type and optional parent from a set of ranked candidates.

    Returns (block_type, parent_type, rank_key).
    """
    for rank_key, (block_type, parent) in _RANK_TO_TAG:
        if rank_key in candidates:
            return block_type, parent, rank_key
    return 'hblkp', None, 'hblkp'


# ---------------------------------------------------------------------------
# Inline tagging
# ---------------------------------------------------------------------------

# Maps HTML element tags to their default Hederis inline type
_INLINE_TYPE_MAP = {
    'i':      'hspanem',
    'em':     'hspanem',
    'b':      'hspanstrong',
    'strong': 'hspanstrong',
    'a':      'hspana',
    'br':     'hspanforcedbreak',
    'sup':    'hspansup',
    'sub':    'hspansub',
    'abbr':   'hspanabbr',
}


def smart_tag_inlines(root):
    """Assign data-hederis-type to inline elements that lack one."""
    for span in root.findall(".//span"):
        cls = span.get("class", "")
        htype = span.get("data-hederis-type", "")
        source = htype if re.match(r"^hspa?n", htype) else cls if re.match(r"^hspa?n", cls) else None
        solo = re.search(r"hspa?n\S*", source).group(0) if source else "hspnspan"
        solo = re.sub(r"0$", "", solo)
        span.set("data-hederis-type", solo)

    for tag, hederis_type in _INLINE_TYPE_MAP.items():
        for el in root.findall(f".//{tag}"):
            if el.get("data-hederis-type") in (None, "hspnspan"):
                el.set("data-hederis-type", hederis_type)

    return root


# ---------------------------------------------------------------------------
# Main tagging
# ---------------------------------------------------------------------------

def smart_tag(root, already_tagged=False):
    """
    Assign Hederis block types to all paragraph elements.

    Builds a frequency profile from style attributes across the document,
    then scores each paragraph and assigns the best-matching type.
    """
    master_dict = {}
    for para in root.findall(".//p"):
        style_profile = para.get("data-styleprofile")
        if style_profile is None:
            continue
        for attr, val in extract_style_dict(style_profile).items():
            master_dict.setdefault(attr, {}).setdefault(val, 0)
            master_dict[attr][val] += 1

    size_rank = process_sizes(master_dict['data-rpr-sz']) if 'data-rpr-sz' in master_dict else []

    prev_rank = 'hblkp'
    is_first_para = False
    titled = False
    title_text = None
    counter = 1

    for para in root.findall(".//p"):
        prev_el = para.getprevious()
        is_first_para = (
            prev_el is None
            or (prev_el.getprevious() is None
                and prev_el.get("data-hederis-type") is not None
                and re.match(r"^hsec", prev_el.get("data-hederis-type")) is not None)
        )

        style_profile = para.get("data-styleprofile")
        text = "".join(get_text_only(para))
        char_count = len(text)
        style_dict = extract_style_dict(style_profile) if style_profile else {}

        candidates = create_ranking(
            style_dict, text, size_rank, prev_rank, char_count,
            master_dict, counter, is_first_para, titled, title_text,
        )

        # Track booktitle before resolving, since it may be overridden below
        if 'booktitle' in candidates:
            titled = True
            title_text = text.lower()

        block_type, parent_type, rank_key = resolve_tag(candidates)
        set_rank = True

        # Text-based overrides take precedence over style-based ranking
        for attr, weight in text_ranking(text, char_count).items():
            if weight > 0:
                block_type = attr
                rank_key = attr
                parent_type = None

        # Respect existing Hederis types already on the element
        existing_type = para.get("data-hederis-type")
        use_existing = False
        if existing_type:
            if re.match(r"^hblk\S+", existing_type):
                use_existing = already_tagged or existing_type not in ("hblkpa", "hblkp")
            elif re.match(r"^(hsec|hwpr)\S+", existing_type):
                use_existing = True
            elif para.get("data-src-style"):
                use_existing = True

        if use_existing:
            block_type = existing_type
            rank_key = existing_type
            parent_type = None
            set_rank = False

        para.set("data-hederis-type", block_type)
        if parent_type is not None:
            para.set("data-parent-style", parent_type)
        if set_rank:
            para.set("data-auto-tagged", "true")

        prev_rank = rank_key
        counter += 1

    return root


def tag_manuscript(root, style_map):
    """
    Main entry point: tag all block and inline elements in root.

    Applies publisher style mappings first (if present), then auto-tags
    paragraphs using smart_tag, and finally tags inlines.
    """
    if root.findall(".//*[@data-tag-display='true']"):
        root = map_src_styles(root, style_map)

    already_tagged = False
    for para in root.findall(".//p"):
        cls = para.get("class", "")
        htype = para.get("data-hederis-type", "")
        source = (htype if re.match(r"^(hblk|hwpr|hsec)", htype)
                  else cls if re.match(r"^(hblk|hwpr|hsec)", cls)
                  else None)
        if source:
            if source != "hblkp":
                already_tagged = True
            solo = re.search(r"(hblk|hwpr|hsec)\S*", source).group(0)
        else:
            solo = "hblkp"
        solo = re.sub(r"0$", "", solo)
        para.set("data-hederis-type", solo)

    root = smart_tag(root, already_tagged)

    for para in root.findall(".//p"):
        cls = para.get("class")
        if not cls or not re.search(r"\S+", cls):
            para.set("class", para.get("data-hederis-type"))

    return smart_tag_inlines(root)
