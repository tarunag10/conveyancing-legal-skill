"""Evidence-gated single dwelling SDLT triage. Never legal approval."""
from __future__ import annotations
import argparse
import json
from datetime import date
from pathlib import Path
from .engine import LegalReviewRequired, money, tax_estimate

CHECKED = '2026-12-04'
SOURCES = {
    'joint': 'https://www.gov.uk/hmrc-internal-manuals/stamp-duty-land-tax-manual/sdltm09764',
    'statute': 'https://www.legislation.gov.uk/ukpga/2003/14/schedule/4ZA',
    'rates': 'https://www.gov.uk/stamp-duty-land-tax/residential-property-rates',
    'residence_statute': 'https://www.legislation.gov.uk/ukpga/2003/14/schedule/9A',
    'residence': 'https://www.gov.uk/guidance/rates-of-stamp-duty-land-tax-for-non-uk-residents',
    'refund': 'https://www.gov.uk/guidance/apply-for-a-refund-of-the-higher-rates-of-stamp-duty-land-tax',
}


def assess_sdlt(record):
    """Return per-person reasons, outstanding evidence, and a separate regime decision.

    Each material fact is {value: ..., evidence: [document IDs with locators]}.
    References are required, but their authenticity/sufficiency is a lawyer's task.
    Unsupported facts block a final regime even if another person triggers higher rates.
    """
    if not isinstance(record, dict):
        raise LegalReviewRequired('SDLT assessment requires an object')
    issues, people, audit = [], [], []

    def fact(obj, key, kind, path):
        cell = obj.get(key)
        label = f'{path}.{key}'
        if not isinstance(cell, dict) or 'value' not in cell:
            issues.append(label + ': missing fact/evidence'); return None
        refs = cell.get('evidence')
        value = cell['value']
        valid = (type(value) is bool if kind is bool else isinstance(value, kind) and not isinstance(value, bool))
        if not valid or not isinstance(refs, list) or not refs or any(not isinstance(r, str) or not r.strip() for r in refs):
            issues.append(label + ': invalid value or missing evidence'); return None
        audit.append({'field': label, 'value': value, 'evidence': refs})
        return value

    jurisdiction = fact(record, 'jurisdiction', str, 'transaction')
    if jurisdiction != 'england':
        return {'status': 'specialist_review', 'regime': None, 'calculation': None,
                'issues': issues + ['Wales requires separate WRA LTT eligibility; other jurisdictions outside this workflow'],
                'approval': 'pending'}
    effective = fact(record, 'effective_date', str, 'transaction')
    try:
        day = date.fromisoformat(effective or '')
    except ValueError:
        day = None; issues.append('effective_date: supply ISO date')
    # Freshness of the eligibility source review is distinct from rate arithmetic.
    if day and (day < date(2025, 4, 1) or day > date.fromisoformat(CHECKED)):
        issues.append('Effective date outside verified eligibility window; check historic/future law and transitions')
    price = fact(record, 'consideration', (str, int, float), 'transaction')
    try:
        value = money(price)
        if value < 0: raise LegalReviewRequired('Negative consideration')
    except (LegalReviewRequired, TypeError):
        value = None; issues.append('consideration: invalid amount')
    simple = fact(record, 'single_dwelling_major_interest_unlinked_no_rent', bool, 'transaction')
    if simple is not True:
        issues.append('Scope requires single dwelling major interest, unlinked purchase, no lease rent')
    # Every special factor must be positively considered, including negative answers.
    flags = fact(record, 'special_factors', list, 'transaction')
    if flags is None or flags:
        issues.append('Special factors require tax specialist review (including reliefs, trusts, minors, companies, mixed use and transitions)')
    subject = fact(record, 'subject_to_lease_over_21_years', bool, 'transaction')
    buyers = record.get('purchasers')
    if not isinstance(buyers, list) or not buyers:
        issues.append('Provide every purchaser'); buyers = []
    ids = [p.get('id') for p in buyers if isinstance(p, dict)]
    if len(ids) != len(buyers) or any(not isinstance(i, str) or not i.strip() for i in ids) or len(set(ids)) != len(ids):
        issues.append('Purchaser IDs must be unique nonempty strings')

    def person(p, path, attributed=False):
        if not isinstance(p, dict):
            issues.append(path + ': invalid person'); return
        start = len(issues)
        individual = fact(p, 'adult_individual', bool, path)
        beneficial = fact(p, 'beneficial_interest', bool, path) if not attributed else True
        if individual is not True or beneficial is not True:
            issues.append(path + ': capacity or no-beneficial-interest exclusion requires specialist review; written evidence and spouse exception must be considered')
        interests = fact(p, 'worldwide_interests', list, path)
        qualifying = False
        if interests is not None:
            for index, interest in enumerate(interests):
                loc = f'{path}.worldwide_interests[{index}]'
                if not isinstance(interest, dict):
                    issues.append(loc + ': invalid interest'); continue
                held = fact(interest, 'held_end_of_effective_day', bool, loc)
                major = fact(interest, 'major_residential_interest', bool, loc)
                reversion = fact(interest, 'subject_to_lease_over_21_years', bool, loc)
                amount = fact(interest, 'share_market_value_gbp', (str, int, float), loc)
                exceptions = fact(interest, 'exceptions', list, loc)
                if exceptions is None or exceptions:
                    issues.append(loc + ': exception needs specialist review (inheritance, trust, divorce, minor or other)')
                try:
                    amount = money(amount)
                    if amount < 0: raise LegalReviewRequired('negative')
                except (LegalReviewRequired, TypeError):
                    issues.append(loc + ': invalid share value'); amount = None
                qualifying |= held is True and major is True and reversion is False and amount is not None and amount >= 40000
        replacement = fact(p, 'replacement', str, path)
        replaces = False
        if replacement == 'completed':
            disposal = fact(p, 'disposal_date', str, path)
            try:
                sold = date.fromisoformat(disposal or '')
                try: earliest = day.replace(year=day.year-3) if day else None
                except ValueError: earliest = day.replace(year=day.year-3, day=28)
                if not day or not earliest <= sold <= day:
                    issues.append(path + ': disposal outside three-year preceding window')
            except ValueError:
                issues.append(path + ': invalid disposal date')
            for key in ('intends_new_main_home', 'old_home_main_within_three_years',
                        'purchaser_and_relevant_spouse_fully_disposed', 'no_intervening_main_home_acquisition'):
                if fact(p, key, bool, path) is not True:
                    issues.append(path + '.' + key + ': replacement condition not established')
            replaces = len(issues) == start
        elif replacement not in ('none', 'sale_pending'):
            issues.append(path + ': replacement must be completed, none or sale_pending')
        # Residence is a separate Sch 9A enquiry; nonresident/spousal deeming remains specialist.
        residence = fact(p, 'sdlt_residence', str, path) if not attributed else 'not_applicable'
        if not attributed and residence == 'uk':
            days = fact(p, 'uk_days_in_365_ending_effective_date', int, path)
            if days is None or not 183 <= days <= 365:
                issues.append(path + ': ordinary UK residence requires evidenced 183-365 end-of-day presence days; other qualifying periods need specialist review')
        if residence not in ('uk', 'not_applicable') or (not attributed and residence == 'not_applicable'):
            issues.append(path + ': Sch 9A residence unresolved/nonresident; consider separate 2% surcharge and spouse deeming')
        higher = (value is not None and value >= 40000 and subject is False and qualifying and not replaces)
        people.append({'id': p.get('id', path), 'attributed_spouse': attributed,
                       'condition_A': None if value is None else value >= 40000,
                       'condition_B': None if subject is None else not subject,
                       'condition_C': qualifying if interests is not None else None,
                       'condition_D': not replaces if replacement in ('completed','none','sale_pending') else None,
                       'higher_rate_trigger': higher if len(issues) == start else None,
                       'replacement': replacement, 'issues': issues[start:],
                       'reason': 'A-D tested individually; share percentage does not apportion transaction rates'})
        if not attributed:
            spouse = fact(p, 'spouse_status', str, path)
            if spouse == 'living_together':
                spouse_record = p.get('spouse')
                # Require explicit attributed profile even if also named as a purchaser.
                if isinstance(spouse_record, dict):
                    for actual in buyers:
                        if isinstance(actual, dict) and actual.get('id') == spouse_record.get('id'):
                            for key in ('worldwide_interests', 'replacement', 'disposal_date', 'intends_new_main_home', 'old_home_main_within_three_years', 'purchaser_and_relevant_spouse_fully_disposed', 'no_intervening_main_home_acquisition'):
                                if actual.get(key) != spouse_record.get(key):
                                    issues.append(path + '.spouse: conflicts with actual purchaser profile: ' + key)
                person(spouse_record, path + '.spouse', True)
            elif spouse not in ('none', 'permanently_separated'):
                issues.append(path + ': spouse/civil partner scope unresolved')

    for index, p in enumerate(buyers): person(p, f'purchasers[{index}]')
    higher = any(p['higher_rate_trigger'] is True for p in people)
    regime = None if issues else ('higher' if higher else 'standard')
    return {'status': 'specialist_review' if issues else 'ready_for_solicitor_review',
            'regime': regime, 'known_higher_rate_trigger': higher, 'people': people,
            'issues': issues, 'audit': audit, 'source_warning': 'Dated source check only; recheck current law, transitions and factual evidence at point of use. Consolidated legislation retrieved showed coverage through 26 November 2026.', 'sources': SOURCES, 'source_checked': CHECKED,
            'refund_review': {
                'status': 'not_determined',
                'higher_rates': 'Pending sale does not remove higher rates now. Reassess ALL purchasers and relevant spouses after disposal; no refund if another trigger remains. Normally dispose within 3 years; claim by later of 12 months after disposal or statutory filing date. Exceptional circumstances require specialist advice.',
                'residence': 'Separate 2% refund: test all individual purchasers under Sch 9A (including spouse rules), 183 days in a qualifying 365-day period within the statutory two-year window; amendment normally within 2 years of effective date.'},
            'approval': 'pending; evidence references do not establish authenticity or legal sufficiency'}


def estimate_assessed_sdlt(record):
    """Determine eligibility first; no arithmetic for unresolved/unsupported cases."""
    result = assess_sdlt(record)
    result['calculation'] = None
    if result['regime']:
        result['calculation'] = tax_estimate('england', record['consideration']['value'],
            record['effective_date']['value'], result['regime'] == 'higher', acknowledge_simple=True)
        result['calculation']['eligibility_status'] = 'Parent assessment selected regime; solicitor review pending'
        result['explanation'] = ('Whole transaction uses ' + result['regime'] +
            ' rates after individual A-D and spouse assessments. Band computation is illustrative, pending solicitor review. No relief or nonresident surcharge has been applied.')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    args = parser.parse_args()
    try:
        result = estimate_assessed_sdlt(json.loads(args.file.read_text(encoding='utf8')))
    except (ValueError, OSError) as exc:
        parser.exit(2, str(exc) + '\n')
    print(json.dumps(result, indent=2))
    return 2 if result['regime'] is None else 0


if __name__ == '__main__':
    raise SystemExit(main())
