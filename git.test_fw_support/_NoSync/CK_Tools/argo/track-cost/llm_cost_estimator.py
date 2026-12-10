#!/usr/bin/env python3
"""LLM cost estimator copied from cgmalpha.test_tools/scripts.

Run with:
  python3 llm_cost_estimator.py --models /full/path/to/models.json --logs /full/path/to/logs_dir
"""

import argparse
import json
import math
import os
from glob import glob
from datetime import datetime


def load_models(models_path):
    with open(models_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    models = {}
    for m in data:
        billing = m.get('billing', {})
        token_prices = billing.get('token_prices', {})
        default = token_prices.get('default', {})
        input_price = default.get('input_price')
        output_price = default.get('output_price')
        if input_price is None or output_price is None:
            continue
        models[m.get('id')] = {
            'name': m.get('name'),
            'input_price_per_1m': float(input_price),
            'output_price_per_1m': float(output_price),
        }
    return models


def estimate_tokens_from_text(text):
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4.0))


def scan_logs_for_usage(logs_dir):
    usage = []
    patterns = ["**/*.jsonl", "**/*.json"]
    files = []
    for p in patterns:
        files.extend(glob(os.path.join(logs_dir, p), recursive=True))
    for fp in files:
        try:
            with open(fp, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception:
            continue
        for line in content.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                j = json.loads(line)
            except Exception:
                continue
            if not isinstance(j, dict):
                continue
            model = j.get('model') or j.get('id') or j.get('attrs', {}).get('model')
            input_tokens = j.get('input_tokens')
            output_tokens = j.get('output_tokens')
            user_msg = j.get('user_message') or j.get('attrs', {}).get('user_message') or j.get('user')
            assistant_msg = j.get('assistant_response') or j.get('assistant') or j.get('attrs', {}).get('assistant_response')
            session_id = j.get('session_id') or j.get('sid') or j.get('attrs', {}).get('session_id')
            if input_tokens is not None or output_tokens is not None:
                usage.append({'model': model or 'unknown', 'input_tokens': int(input_tokens or 0), 'output_tokens': int(output_tokens or 0), 'source': fp, 'session_id': session_id})
            elif user_msg or assistant_msg:
                it = estimate_tokens_from_text(user_msg) if user_msg else 0
                ot = estimate_tokens_from_text(assistant_msg) if assistant_msg else 0
                usage.append({'model': model or 'unknown', 'input_tokens': it, 'output_tokens': ot, 'source': fp, 'estimated': True, 'session_id': session_id})
    return usage


def scan_sessions(logs_dir):
    """Scan logs for session_start entries and return dict of sessions.

    Returns mapping session_id -> {id, timestamp, cwd, repository, source}
    """
    sessions = {}
    patterns = ["**/*.jsonl", "**/*.json"]
    files = []
    for p in patterns:
        files.extend(glob(os.path.join(logs_dir, p), recursive=True))
    for fp in files:
        try:
            with open(fp, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        j = json.loads(line)
                    except Exception:
                        continue
                    if not isinstance(j, dict):
                        continue
                    t = j.get('type') or j.get('name')
                    if t != 'session_start':
                        continue
                    sid = j.get('sid') or j.get('session_id') or j.get('attrs', {}).get('session_id') or j.get('spanId')
                    ts = j.get('timestamp') or j.get('attrs', {}).get('created_at') or j.get('ts')
                    cwd = j.get('cwd') or j.get('attrs', {}).get('cwd') or j.get('attrs', {}).get('cwd')
                    repo = j.get('repository') or j.get('attrs', {}).get('repository')
                    if not sid:
                        continue
                    # normalize timestamp: handle ISO or epoch-ms numeric strings
                    parsed = None
                    if ts:
                        try:
                            if isinstance(ts, (int, float)) or (isinstance(ts, str) and ts.isdigit()):
                                parsed = datetime.fromtimestamp(int(ts) / 1000.0)
                            else:
                                parsed = datetime.fromisoformat(str(ts).replace('Z', '+00:00'))
                        except Exception:
                            parsed = None
                    sessions[sid] = {
                        'id': sid,
                        'timestamp': parsed.isoformat() if parsed else (str(ts) if ts else ''),
                        'cwd': cwd or '',
                        'repository': repo or '',
                        'source': fp,
                    }
        except Exception:
            continue
    return sessions


def parse_date(s):
    if not s:
        return None
    # Accept YYYY-MM-DD or full ISO
    for fmt in ('%Y-%m-%d', '%Y-%m-%dT%H:%M:%S'):
        try:
            return datetime.strptime(s, fmt)
        except Exception:
            pass
    try:
        return datetime.fromisoformat(s)
    except Exception:
        return None


def format_sessions(sessions, out_format='table', out_path=None):
    # sessions: mapping id -> {id,timestamp,cwd,repository,source}
    # sessions_costs: optional mapping id -> float
    # If caller provided estimated costs, include column
    rows = []
    for sid, s in sessions.items():
        ts = s.get('timestamp') or ''
        # produce human readable
        human = ts
        if ts:
            try:
                # if numeric epoch-ms
                if isinstance(ts, str) and ts.isdigit():
                    t = datetime.fromtimestamp(int(ts) / 1000.0)
                    human = t.strftime('%Y-%m-%d %H:%M:%S')
                else:
                    t = datetime.fromisoformat(ts.replace('Z', '+00:00'))
                    human = t.strftime('%Y-%m-%d %H:%M:%S')
            except Exception:
                human = ts
        row = {'session_id': sid, 'timestamp': ts, 'when': human, 'cwd': s.get('cwd',''), 'repository': s.get('repository',''), 'source': s.get('source','')}
        if 'estimated_cost' in s:
            row['estimated_cost'] = float(s.get('estimated_cost') or 0.0)
        rows.append(row)

    if out_format == 'json':
        if out_path:
            with open(out_path, 'w', encoding='utf-8') as f:
                json.dump(rows, f, indent=2)
        else:
            print(json.dumps(rows, indent=2))
        return
    if out_format == 'csv':
        import csv, sys
        # include estimated_cost if present in rows
        headers = ['session_id','timestamp','when','cwd','repository','source']
        if any('estimated_cost' in r for r in rows):
            headers.append('estimated_cost')
        if out_path:
            with open(out_path, 'w', newline='', encoding='utf-8') as f:
                w = csv.writer(f)
                w.writerow(headers)
                for r in rows:
                    row = [r['session_id'], r['timestamp'], r['when'], r['cwd'], r['repository'], r['source']]
                    if 'estimated_cost' in r:
                        row.append(f"{r['estimated_cost']:.6f}")
                    w.writerow(row)
        else:
            w = csv.writer(sys.stdout)
            w.writerow(headers)
            for r in rows:
                row = [r['session_id'], r['timestamp'], r['when'], r['cwd'], r['repository'], r['source']]
                if 'estimated_cost' in r:
                    row.append(f"{r['estimated_cost']:.6f}")
                w.writerow(row)
        return
    # default: table
    # compute widths
    hdr = ['session_id','when','cwd','repository','source']
    cols = {h:len(h) for h in hdr}
    for r in rows:
        for h in hdr:
            cols[h] = max(cols[h], len(str(r.get(h,''))))
    # print header
    line = '  '.join(h.ljust(cols[h]) for h in hdr)
    print(line)
    print('-' * len(line))
    for r in rows:
        print('  '.join(str(r.get(h,'')).ljust(cols[h]) for h in hdr))


def aggregate_costs(usage_list, models_map):
    per_model = {}
    total_cost = 0.0
    for u in usage_list:
        mid = u.get('model') or 'unknown'
        input_tokens = u.get('input_tokens', 0)
        output_tokens = u.get('output_tokens', 0)
        model_info = models_map.get(mid)
        if model_info:
            ip = model_info['input_price_per_1m'] / 1_000_000.0
            op = model_info['output_price_per_1m'] / 1_000_000.0
        else:
            fallback = models_map.get('gpt-5.4-mini') or next(iter(models_map.values()), None)
            if fallback:
                ip = fallback['input_price_per_1m'] / 1_000_000.0
                op = fallback['output_price_per_1m'] / 1_000_000.0
            else:
                ip = op = 0.0
        cost = input_tokens * ip + output_tokens * op
        total_cost += cost
        pm = per_model.setdefault(mid, {'input_tokens': 0, 'output_tokens': 0, 'cost': 0.0})
        pm['input_tokens'] += input_tokens
        pm['output_tokens'] += output_tokens
        pm['cost'] += cost
    return per_model, total_cost

def scan_usage_from_file(fp):
    """Scan a single file for usage entries, returning the same record shape as scan_logs_for_usage."""
    usage = []
    try:
        with open(fp, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    j = json.loads(line)
                except Exception:
                    continue
                if not isinstance(j, dict):
                    continue
                model = j.get('model') or j.get('id') or j.get('attrs', {}).get('model')
                input_tokens = j.get('input_tokens')
                output_tokens = j.get('output_tokens')
                user_msg = j.get('user_message') or j.get('attrs', {}).get('user_message') or j.get('user')
                assistant_msg = j.get('assistant_response') or j.get('assistant') or j.get('attrs', {}).get('assistant_response')
                session_id = j.get('session_id') or j.get('sid') or j.get('attrs', {}).get('session_id')
                if input_tokens is not None or output_tokens is not None:
                    usage.append({'model': model or 'unknown', 'input_tokens': int(input_tokens or 0), 'output_tokens': int(output_tokens or 0), 'source': fp, 'session_id': session_id})
                elif user_msg or assistant_msg:
                    it = estimate_tokens_from_text(user_msg) if user_msg else 0
                    ot = estimate_tokens_from_text(assistant_msg) if assistant_msg else 0
                    usage.append({'model': model or 'unknown', 'input_tokens': it, 'output_tokens': ot, 'source': fp, 'estimated': True, 'session_id': session_id})
    except Exception:
        pass
    return usage


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--models', required=True, help='models.json path')
    p.add_argument('--logs', required=True, help='directory with debug logs (json/jsonl)')
    p.add_argument('--list-models', action='store_true', help='List available models from models.json and exit')
    p.add_argument('--list-sessions', action='store_true', help='List discovered sessions and exit')
    p.add_argument('--output-format', choices=['table','csv','json'], default='table', help='Output format for session list')
    p.add_argument('--export-csv', help='Write session list CSV to this path (overrides default)')
    p.add_argument('--start-date', help='Filter sessions starting from this date (YYYY-MM-DD or ISO)')
    p.add_argument('--end-date', help='Filter sessions up to this date (YYYY-MM-DD or ISO)')
    p.add_argument('--session-id', help='Analyze only this session id')
    args = p.parse_args()

    # Resolve models.json: if the provided path doesn't exist, try to find one under the logs dir
    models_path = args.models
    if not os.path.exists(models_path):
        print(f"models.json not found at {models_path}; attempting to discover under logs dir {args.logs}")
        candidates = glob(os.path.join(args.logs, '**', 'models.json'), recursive=True)
        if candidates:
            models_path = candidates[0]
            print(f'Found models.json at {models_path}')
        else:
            print('No models.json discovered; continuing without explicit pricing (costs will use fallback or be zero)')
            models_path = None

    models = load_models(models_path) if models_path else {}
    if not models:
        print('No model pricing loaded')
    else:
        print('Loaded pricing for models:', ', '.join(models.keys()))

    # Support listing models
    if args.list_models:
        print('\nAvailable models:')
        for mid, info in models.items():
            print(f"- {mid}: {info.get('name')} input_per_1M={info.get('input_price_per_1m')} output_per_1M={info.get('output_price_per_1m')}")
        return

    # discover sessions
    sessions = scan_sessions(args.logs)
    if args.list_sessions:
        # print in requested format
        format_sessions({k:v for k,v in sorted(sessions.items(), key=lambda kv: kv[1].get('timestamp') or '')}, out_format=args.output_format, out_path=args.export_csv)
        if args.export_csv:
            print(f'Wrote sessions to {args.export_csv}')
        return

    # Apply date/session filters
    start = parse_date(args.start_date)
    end = parse_date(args.end_date)
    selected_sessions = None
    if args.session_id:
        selected_sessions = {args.session_id}
    elif start or end:
        selected_sessions = set()
        for sid, s in sessions.items():
            ts = s.get('timestamp')
            if not ts:
                continue
            try:
                t = datetime.fromisoformat(ts.replace('Z', '+00:00'))
            except Exception:
                continue
            if start and t < start:
                continue
            if end and t > end:
                continue
            selected_sessions.add(sid)
        print(f'Filtering to {len(selected_sessions)} sessions by date range')
        # If user requested date-range filtering, also export sessions CSV to default path unless user supplied --export-csv
        export_path = args.export_csv if args.export_csv else os.path.join(os.path.dirname(__file__), 'sessions.csv')
        # build filtered sessions mapping
        filtered_sessions_map = {k:v for k,v in sessions.items() if k in selected_sessions}
        if filtered_sessions_map:
            # compute estimated cost per session by scanning the session source file (or falling back to global scan)
            sessions_with_costs = {}
            for sid, s in filtered_sessions_map.items():
                src = s.get('source') or ''
                session_usage = []
                if src and os.path.exists(src):
                    session_usage = scan_usage_from_file(src)
                else:
                    # fallback to scanning all logs and filtering by session id
                    all_usage = scan_logs_for_usage(args.logs)
                    session_usage = [u for u in all_usage if (u.get('session_id') == sid) or (sid in (u.get('source') or ''))]
                # further filter to entries that belong to this session id when possible
                session_usage = [u for u in session_usage if (u.get('session_id') == sid) or (sid in (u.get('source') or ''))]
                _, sess_total = aggregate_costs(session_usage, models)
                s2 = dict(s)
                s2['estimated_cost'] = sess_total
                sessions_with_costs[sid] = s2
            format_sessions(sessions_with_costs, out_format='csv', out_path=export_path)
            print(f'Exported {len(sessions_with_costs)} sessions to {export_path}')

    usage = scan_logs_for_usage(args.logs)

    # Filter usage records by session if requested
    if selected_sessions is not None:
        filtered = []
        for u in usage:
            sid = u.get('session_id') or u.get('sid') or ''
            src = u.get('source', '')
            if sid and sid in selected_sessions:
                filtered.append(u)
            else:
                # fallback: if filename contains session id
                matched = False
                for s in selected_sessions:
                    if s and s in src:
                        matched = True
                        break
                if matched:
                    filtered.append(u)
        usage = filtered

    print(f'Found {len(usage)} usage/estimate records in {args.logs}')

    per_model, total = aggregate_costs(usage, models)

    if per_model:
        print('\nPer-model summary:')
        for mid, v in per_model.items():
            name = models.get(mid, {}).get('name', '')
            print(f"- {mid} {name}: input_tokens={v['input_tokens']} output_tokens={v['output_tokens']} cost=${v['cost']:.6f}")
    else:
        print('No token usage records found in logs.')

    print(f'\nEstimated total cost: ${total:.6f}')

if __name__ == '__main__':
    main()
