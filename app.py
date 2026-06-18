import os
import sqlite3
import json
import requests
import math
from flask import Flask, request, render_template, jsonify, send_from_directory, Response

app = Flask(__name__)

# Constants
TABLES = {
    "insane": "https://darksabun.club/table/archive/insane1/header.json",
    "stella": "https://stellabms.xyz/st/header.json",
    "satellite": "https://stellabms.xyz/sl/header.json"
}

# The URL from which the user will distribute the scraped IR data.
# For local testing, we can point to a local file.
IR_DATA_URL = os.environ.get("IR_DATA_URL", "http://localhost:5000/static/ir_data.json")

# In-memory cache for table data
table_data_cache = {}

def fetch_table_data():
    if table_data_cache:
        return table_data_cache

    for name, url in TABLES.items():
        try:
            r = requests.get(url)
            header = r.json()
            data_url = header.get("data_url")
            
            # Resolve relative data_url if needed
            if not data_url.startswith("http"):
                base_url = url.rsplit("/", 1)[0]
                data_url = f"{base_url}/{data_url}"
                
            r_data = requests.get(data_url)
            charts = r_data.json()
            table_data_cache[name] = {
                "header": header,
                "charts": charts
            }
        except Exception as e:
            print(f"Failed to fetch table {name}: {e}")
            
    return table_data_cache

def fetch_ir_data():
    try:
        if IR_DATA_URL.startswith("http://localhost:5000/") or IR_DATA_URL.startswith("http://127.0.0.1:5000/"):
            # Avoid deadlock/timeout by reading the local file directly
            local_path = IR_DATA_URL.split("5000/")[-1]
            if os.path.exists(local_path):
                with open(local_path, "r", encoding="utf-8") as f:
                    return json.load(f)
                    
        r = requests.get(IR_DATA_URL, timeout=5)
        return r.json()
    except Exception as e:
        print(f"Failed to fetch IR data: {e}")
        # Return a dummy dict if fetching fails, so the app doesn't crash
        return {}

def parse_score_db(db_path):
    # Connect to SQLite
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    user_lamps = {}
    db_type = "Unknown"
    
    try:
        cursor.execute("SELECT sha256, clear, playcount FROM score")
        rows = cursor.fetchall()
        db_type = "beatoraja"
        for row in rows:
            if "playcount" in row.keys() and row["playcount"] == 0:
                continue
            c = row["clear"]
            fl = -1
            if c >= 8: fl = 4
            elif c >= 6: fl = 3
            elif c == 5: fl = 2
            elif c >= 2: fl = 1
            elif c == 1: fl = 0
            if fl != -1:
                user_lamps[row["sha256"].lower()] = fl
            
        # Try attaching songdata.db for md5 mapping
        songdata_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(db_path))), "songdata.db")
        if os.path.exists(songdata_path):
            try:
                conn.execute(f"ATTACH DATABASE '{songdata_path}' AS songdb")
                query = "SELECT s.md5, sc.clear, sc.playcount FROM songdb.song s JOIN score sc ON s.sha256 = sc.sha256"
                cursor.execute(query)
                for row in cursor.fetchall():
                    if "playcount" in row.keys() and row["playcount"] == 0:
                        continue
                    if row["md5"]:
                        c = row["clear"]
                        fl = -1
                        if c >= 8: fl = 4
                        elif c >= 6: fl = 3
                        elif c == 5: fl = 2
                        elif c >= 2: fl = 1
                        elif c == 1: fl = 0
                        if fl != -1:
                            user_lamps[row["md5"].lower()] = max(user_lamps.get(row["md5"].lower(), 0), fl)
                conn.execute("DETACH DATABASE songdb")
            except Exception as e:
                print(f"Error attaching songdata.db: {e}")
    except Exception as e:
        # Not beatoraja, try LR2
        pass
        
    if db_type == "Unknown":
        # Try LR2 schema: score table has hash and clear
        try:
            cursor.execute("SELECT hash, clear, playcount FROM score")
            rows = cursor.fetchall()
            db_type = "LR2"
            for row in rows:
                if "playcount" in row.keys() and row["playcount"] == 0:
                    continue
                c = row["clear"]
                fl = -1
                if c >= 6: fl = 4   # FC/PERFECT
                elif c == 5: fl = 3 # HARD
                elif c == 4: fl = 2 # NORMAL
                elif c == 3: fl = 1 # EASY
                elif c == 2: fl = 0 # ASSIST (Map to FAILED)
                elif c == 1: fl = 0 # FAILED
                if fl != -1:
                    user_lamps[row["hash"].lower()] = max(user_lamps.get(row["hash"].lower(), 0), fl)
        except Exception as e:
            pass

    conn.close()
    return user_lamps, db_type

def safe_float(val, default=99.0):
    try:
        return float(val)
    except (ValueError, TypeError):
        return default

def calculate_recommendations(user_lamps, ir_data, tables):
    recommend = []
    weapon = []
    all_charts = []
    
    import statistics
    folder_medians = {}
    for table_name, t_data in tables.items():
        for chart in t_data["charts"]:
            level_str = str(chart.get("level", "0"))
            if "?" in level_str: continue
            md5 = chart.get("md5", "").lower()
            sha256 = chart.get("sha256", "").lower()
            c_stats = ir_data.get(md5, ir_data.get(sha256, {}))
            if c_stats.get("diff_easy", 99.0) < 99.0:
                key = (table_name, level_str)
                if key not in folder_medians:
                    folder_medians[key] = {"e": [], "n": [], "h": [], "f": [], "d": []}
                folder_medians[key]["e"].append(c_stats.get("diff_easy"))
                folder_medians[key]["n"].append(c_stats.get("diff_normal"))
                folder_medians[key]["h"].append(c_stats.get("diff_hard"))
                folder_medians[key]["f"].append(c_stats.get("diff_fc"))
                folder_medians[key]["d"].append(c_stats.get("disc", 1.0))
    for k in folder_medians:
        for metric in folder_medians[k]:
            folder_medians[k][metric] = statistics.median(folder_medians[k][metric]) if folder_medians[k][metric] else 99.0

    # 1. Estimate user skill on a unified scale using GRM MLE
    played_charts = []
    
    for table_name, t_data in tables.items():
        offset = 0
        if table_name == "stella":
            offset = 20
        elif table_name == "satellite":
            offset = 17
            
        for chart in t_data["charts"]:
            level_str = str(chart.get("level", "0"))
            if "?" in level_str:
                continue
                
            md5 = chart.get("md5", "").lower()
            sha256 = chart.get("sha256", "").lower()
            level = safe_float(level_str)
            
            if table_name == "stella":
                base_star = level + 20.0
            elif table_name == "satellite":
                sl_map = {0: 0.0, 1: 1.5, 2: 3.0, 3: 4.5, 4: 6.5, 5: 8.5, 6: 10.5, 7: 12.0, 8: 13.5, 9: 15.5, 10: 16.5, 11: 17.5, 12: 18.5}
                base_star = sl_map.get(int(level), level * 1.5)
            else:
                base_star = level
            
            lamp_mapped = user_lamps.get(md5, user_lamps.get(sha256, -1))
            if lamp_mapped != -1:
                # user has played this chart
                c_stats = ir_data.get(md5, ir_data.get(sha256, {}))
                
                # Calculate dynamic difficulties for skill estimation
                def calc_b(rate, offset):
                    r = max(0.05, min(0.95, rate))
                    return (base_star + 2.0 + offset) - (1.0/1.7) * math.log(r / (1.0 - r))
                    
                rate_easy = c_stats.get("rate_easy", c_stats.get("clear_rate", 0.5))
                rate_normal = c_stats.get("rate_normal", c_stats.get("clear_rate", 0.5))
                rate_hard = c_stats.get("rate_hard", 0.0)
                rate_fc = c_stats.get("rate_fc", 0.0)
                
                def get_b(key, fallback_offset, rate, metric):
                    val = c_stats.get(key, 99.0)
                    if val >= 99.0:
                        f_key = (table_name, level_str)
                        if f_key in folder_medians and folder_medians[f_key][metric] < 99.0:
                            return folder_medians[f_key][metric]
                        return calc_b(rate, fallback_offset)
                    return val

                played_charts.append({
                    "lamp": lamp_mapped,
                    "b_easy": get_b("diff_easy", -1.0, rate_easy, "e"),
                    "b_normal": get_b("diff_normal", 0.0, rate_normal, "n"),
                    "b_hard": get_b("diff_hard", 2.0, rate_hard, "h"),
                    "b_fc": get_b("diff_fc", 13.0, rate_fc, "f"),
                    "a": folder_medians.get((table_name, level_str), {}).get("d", 1.0) if c_stats.get("diff_easy", 99.0) >= 99.0 else c_stats.get("disc", c_stats.get("discrimination", 1.0))
                })
                
    def p_star(a, b, theta):
        exponent = -1.7 * a * (theta - b)
        if exponent > 50: return 0.0
        if exponent < -50: return 1.0
        return 1.0 / (1.0 + math.exp(exponent))

    def log_likelihood(theta):
        ll = 0.0
        for c in played_charts:
            a = c["a"]
            lamp = c["lamp"]
            pe = p_star(a, c["b_easy"], theta)
            pn = p_star(a, c["b_normal"], theta)
            ph = p_star(a, c["b_hard"], theta)
            pf = p_star(a, c["b_fc"], theta)
            
            if lamp == 0:
                p_exact = max(1e-10, 1.0 - pe)
            elif lamp == 1:
                p_exact = max(1e-10, pe - pn)
            elif lamp == 2:
                p_exact = max(1e-10, pn - ph)
            elif lamp == 3:
                p_exact = max(1e-10, ph - pf)
            else: # FC or above
                p_exact = max(1e-10, pf)
            
            ll += math.log(p_exact)
        return ll

    if played_charts:
        all_failed = all(c["lamp"] == 0 for c in played_charts)
        all_fc = all(c["lamp"] >= 4 for c in played_charts)
        
        if all_failed:
            user_skill = 0.0
        elif all_fc:
            user_skill = 40.0
        else:
            # Ternary search to find maximum of log_likelihood
            low, high = -10.0, 50.0
            for _ in range(60):
                m1 = low + (high - low) / 3.0
                m2 = high - (high - low) / 3.0
                
                if log_likelihood(m1) < log_likelihood(m2):
                    low = m1
                else:
                    high = m2
            user_skill = (low + high) / 2.0
    else:
        user_skill = 0.0

    for table_name, t_data in tables.items():
        prefix = "★" if table_name == "insane" else "st" if table_name == "stella" else "sl"
        offset = 0
        if table_name == "stella":
            offset = 20
        elif table_name == "satellite":
            offset = 17
            
        for chart in t_data["charts"]:
            level_str = str(chart.get("level", "0"))
            if "?" in level_str:
                continue
                
            md5 = chart.get("md5", "").lower()
            sha256 = chart.get("sha256", "").lower()
            level = safe_float(level_str)
            title = chart.get("title", "Unknown")
            
            table_str = f"{prefix}{level_str}"
            if table_name == "stella":
                base_star = level + 20.0
            elif table_name == "satellite":
                sl_map = {0: 0.0, 1: 1.5, 2: 3.0, 3: 4.5, 4: 6.5, 5: 8.5, 6: 10.5, 7: 12.0, 8: 13.5, 9: 15.5, 10: 16.5, 11: 17.5, 12: 18.5}
                base_star = sl_map.get(int(level), level * 1.5)
            else:
                base_star = level
            
            lamp_mapped = user_lamps.get(md5, user_lamps.get(sha256, -1))
            frontend_lamp = lamp_mapped
                
            c_stats = ir_data.get(md5, ir_data.get(sha256, {}))
            
            # Calculate dynamic diff_irt based on the current table's base_star and raw clear rates
            def calc_target(rate, offset):
                r = max(0.05, min(0.95, rate))
                return (base_star + 2.0 + offset) - (1.0/1.7) * math.log(r / (1.0 - r))

            rate_easy = c_stats.get("rate_easy", c_stats.get("clear_rate", 0.5))
            rate_normal = c_stats.get("rate_normal", c_stats.get("clear_rate", 0.5))
            rate_hard = c_stats.get("rate_hard", 0.0)
            rate_fc = c_stats.get("rate_fc", 0.0)

            def get_target(key, fallback_offset, rate, metric):
                val = c_stats.get(key, 99.0)
                if val >= 99.0:
                    f_key = (table_name, level_str)
                    if f_key in folder_medians and folder_medians[f_key][metric] < 99.0:
                        return folder_medians[f_key][metric]
                    return calc_target(rate, fallback_offset)
                return val

            d_easy = get_target("diff_easy", -1.0, rate_easy, "e")
            d_normal = get_target("diff_normal", 0.0, rate_normal, "n")
            d_hard = get_target("diff_hard", 2.0, rate_hard, "h")
            d_fc = get_target("diff_fc", 13.0, rate_fc, "f")
            
            if frontend_lamp <= 0: diff_irt = d_easy
            elif frontend_lamp == 1: diff_irt = d_normal
            elif frontend_lamp == 2: diff_irt = d_hard
            else: diff_irt = d_fc
            
            if frontend_lamp <= 0: current_lamp_diff = 0.0
            elif frontend_lamp == 1: current_lamp_diff = d_easy
            elif frontend_lamp == 2: current_lamp_diff = d_normal
            elif frontend_lamp == 3: current_lamp_diff = d_hard
            else: current_lamp_diff = d_fc
            
            estimated_diff = d_easy # Show EASY clear difficulty in UI to match walkure.net
            disc_irt = folder_medians.get((table_name, level_str), {}).get("d", 1.0) if c_stats.get("diff_easy", 99.0) >= 99.0 else c_stats.get("disc", c_stats.get("discrimination", 1.0))
            
            # Calculate Clear Probability using IRT formula
            # Walkure formula: P* = 1 / (1 + exp(-1.7 * a * (theta - b)))
            exponent = -1.7 * disc_irt * (user_skill - diff_irt)
            exponent = max(min(exponent, 50), -50)
            prob = 1.0 / (1.0 + math.exp(exponent))
            
            exponent_current = -1.7 * disc_irt * (user_skill - current_lamp_diff)
            exponent_current = max(min(exponent_current, 50), -50)
            prob_current = 1.0 / (1.0 + math.exp(exponent_current))
            
            row = [
                table_str,
                title,
                frontend_lamp,
                estimated_diff,
                diff_irt,
                disc_irt,
                prob,
                md5,
                c_stats.get("clear_rate", 0.0),
                current_lamp_diff,
                {
                    "diff_easy": d_easy,
                    "diff_normal": d_normal,
                    "diff_hard": d_hard,
                    "diff_fc": d_fc,
                    "rate_easy": rate_easy,
                    "rate_normal": rate_normal,
                    "rate_hard": rate_hard,
                    "rate_fc": rate_fc
                },
                prob_current
            ]
            
            all_charts.append(row)
            
            if frontend_lamp != -1:
                if frontend_lamp < 3: # Not Hard Cleared
                    recommend.append(row)
                if frontend_lamp >= 1: # Cleared at least Easy
                    weapon.append(row)
                
    return {
        "recommend": recommend,
        "weapon": weapon,
        "all_charts": all_charts,
        "user_skill": user_skill
    }

@app.route("/")
def index():
    # Pass initial dummy data, will be updated via AJAX
    return render_template("index.html")

@app.route("/api/calculate", methods=["POST", "GET"])
def api_calculate():
    config_path = "config.json"
    db_path = None
    output_limit = 0
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
                db_path = config.get("score_db_path")
                output_limit = config.get("table_output_limit", 0)
        except Exception as e:
            print(f"Error reading config: {e}")
            
    if request.method == "POST":
        data = request.json or {}
        if "table_output_limit" in data:
            try:
                output_limit = int(data["table_output_limit"])
                if os.path.exists(config_path):
                    with open(config_path, "r", encoding="utf-8") as f:
                        config = json.load(f)
                else:
                    config = {}
                config["table_output_limit"] = output_limit
                with open(config_path, "w", encoding="utf-8") as f:
                    json.dump(config, f, indent=4)
            except ValueError:
                pass

    if not db_path or not os.path.exists(db_path):
        return jsonify({"error": "score.db is not configured or file not found. Please use the launcher to set the path."}), 400
        
    os.makedirs("tmp", exist_ok=True)
    
    try:
        user_lamps, db_type = parse_score_db(db_path)
        tables = fetch_table_data()
        ir_data = fetch_ir_data()
        
        result = calculate_recommendations(user_lamps, ir_data, tables)
        
        # Add parsed count for debugging
        result["parsed_scores"] = len(user_lamps)
        result["db_type"] = db_type
        
        # Save the result so we can generate the custom folder easily
        with open("tmp/last_result.json", "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False)
            
        return jsonify(result)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

@app.route("/table/<target>/table.html")
def table_html_target(target):
    if target.lower() not in ["easy", "normal", "hard"]:
        return "Not Found", 404
        
    return render_template("table.html", target=target)

@app.route("/table/<target>/header.json")
def table_header_target(target):
    if target.lower() not in ["easy", "normal", "hard"]:
        return jsonify({"error": "invalid target"})
        
    all_charts = []
    if os.path.exists("tmp/last_result.json"):
        with open("tmp/last_result.json", "r", encoding="utf-8") as f:
            res = json.load(f)
        all_charts = res.get("all_charts", [])
        
    unique_levels = set()
    for row in all_charts:
        unique_levels.add(row[0])
        
    def level_sort_key(lv):
        prefix = ""
        num = 0.0
        if lv.startswith("★"):
            prefix = "A"
            try: num = float(lv[1:])
            except: pass
        elif lv.startswith("sl"):
            prefix = "B"
            try: num = float(lv[2:])
            except: pass
        elif lv.startswith("st"):
            prefix = "C"
            try: num = float(lv[2:])
            except: pass
        else:
            prefix = "Z" + lv
        return (prefix, num)
        
    level_order = sorted(list(unique_levels), key=level_sort_key)
    if not level_order:
        level_order = ["EASY"] # Fallback dummy level
        
    header_data = {
        "name": f"BMS Nexus {target.upper()}",
        "symbol": f"NR{target[0].upper()}",
        "data_url": "data.json",
        "level_order": level_order
    }
    return Response(json.dumps(header_data, indent=4, ensure_ascii=False), mimetype='application/json; charset=utf-8')

@app.route("/table/<target>/data.json")
def table_data_target(target):
    if target.lower() not in ["easy", "normal", "hard"]:
        return jsonify([])
        
    all_charts = []
    user_skill = 0.0
    if os.path.exists("tmp/last_result.json"):
        with open("tmp/last_result.json", "r", encoding="utf-8") as f:
            res = json.load(f)
        all_charts = res.get("all_charts", [])
        user_skill = res.get("user_skill", 0.0)
        
    target_idx = {"easy": 1, "normal": 2, "hard": 3}.get(target.lower(), 1)
    target_key = {"easy": "diff_easy", "normal": "diff_normal", "hard": "diff_hard"}.get(target.lower(), "diff_easy")
    
    filtered = []
    for row in all_charts:
        current_lamp = row[2]
        if current_lamp < target_idx:
            c_stats = row[10] if len(row) > 10 else {}
            diff_irt = c_stats.get(target_key, row[4])
            disc_irt = row[5]
            
            exponent = 1.7 * disc_irt * (diff_irt - user_skill)
            
            # For JSON output, calculate bounded prob just for display/API if needed
            bounded_exponent = max(min(exponent, 50), -50)
            target_prob = 1.0 / (1.0 + math.exp(bounded_exponent))
            
            filtered.append((row, target_prob, exponent))
            
    # Sort by exponent ASCENDING (smallest exponent = highest probability = easiest)
    sorted_songs = sorted(filtered, key=lambda x: x[2])
    
    # Read output limit from config
    output_limit = 0
    if os.path.exists("config.json"):
        try:
            with open("config.json", "r", encoding="utf-8") as f:
                config = json.load(f)
                output_limit = config.get("table_output_limit", 0)
        except Exception:
            pass
            
    # Group by folder (level)
    folders = {}
    for item in sorted_songs:
        row = item[0]
        lv = row[0]
        if lv not in folders:
            folders[lv] = []
        folders[lv].append(row)
        
    out_data = []
    for lv, songs in folders.items():
        if output_limit > 0:
            top_songs = songs[:output_limit]
        else:
            top_songs = songs
            
        for row in top_songs:
            out_data.append({
                "title": row[1],
                "md5": row[7],
                "level": lv
            })
        
    if not out_data:
        out_data.append({
            "title": "BMS Nexus - NO DATA (Please click Refresh in the Web UI)",
            "md5": "00000000000000000000000000000000",
            "level": "EASY"
        })
        
    return Response(json.dumps(out_data, indent=4, ensure_ascii=False), mimetype='application/json; charset=utf-8')

def get_all_estimates(ir_data, tables):
    import math
    import statistics
    import re
    
    folder_medians = {}
    for table_name, t_data in tables.items():
        for chart in t_data["charts"]:
            level_str = str(chart.get("level", "0"))
            if "?" in level_str: continue
            md5 = chart.get("md5", "").lower()
            sha256 = chart.get("sha256", "").lower()
            c_stats = ir_data.get(md5, ir_data.get(sha256, {}))
            if c_stats.get("diff_easy", 99.0) < 99.0:
                key = (table_name, level_str)
                if key not in folder_medians:
                    folder_medians[key] = {"e": [], "n": [], "h": [], "f": [], "d": []}
                folder_medians[key]["e"].append(c_stats.get("diff_easy"))
                folder_medians[key]["n"].append(c_stats.get("diff_normal"))
                folder_medians[key]["h"].append(c_stats.get("diff_hard"))
                folder_medians[key]["f"].append(c_stats.get("diff_fc"))
                folder_medians[key]["d"].append(c_stats.get("disc", 1.0))
    
    for k in folder_medians:
        for metric in folder_medians[k]:
            folder_medians[k][metric] = statistics.median(folder_medians[k][metric]) if folder_medians[k][metric] else 99.0

    out = []
    for table_name, t_data in tables.items():
        prefix = "★" if table_name == "insane" else "st" if table_name == "stella" else "sl"
        offset = 0
        if table_name == "stella":
            offset = 20
        elif table_name == "satellite":
            offset = 17
            
        for chart in t_data["charts"]:
            level_str = str(chart.get("level", "0"))
            if "?" in level_str: continue
                
            md5 = chart.get("md5", "").lower()
            sha256 = chart.get("sha256", "").lower()
            c_stats = ir_data.get(md5, ir_data.get(sha256, {}))
            table_str = f"{prefix}{level_str}"
            
            def safe_float(s):
                try: return float(re.sub(r"[^\d.]", "", str(s)))
                except: return 0.0
                
            level = safe_float(level_str)
            if table_name == "stella":
                base_star = level + 20.0
            elif table_name == "satellite":
                sl_map = {0: 0.0, 1: 1.5, 2: 3.0, 3: 4.5, 4: 6.5, 5: 8.5, 6: 10.5, 7: 12.0, 8: 13.5, 9: 15.5, 10: 16.5, 11: 17.5, 12: 18.5}
                base_star = sl_map.get(int(level), level * 1.5)
            else:
                base_star = level
                
            def calc_b(rate, off):
                r = max(0.05, min(0.95, rate))
                return (base_star + 2.0 + off) - (1.0/1.7) * math.log(r / (1.0 - r))
                
            rate_easy = c_stats.get("rate_easy", c_stats.get("clear_rate", 0.5))
            rate_normal = c_stats.get("rate_normal", c_stats.get("clear_rate", 0.5))
            rate_hard = c_stats.get("rate_hard", 0.0)
            rate_fc = c_stats.get("rate_fc", 0.0)
            
            def get_target(key, fallback_offset, rate, metric):
                val = c_stats.get(key, 99.0)
                if val >= 99.0:
                    f_key = (table_name, level_str)
                    if f_key in folder_medians and folder_medians[f_key][metric] < 99.0:
                        return folder_medians[f_key][metric]
                    return calc_b(rate, fallback_offset)
                return val
                
            d_easy = get_target("diff_easy", -1.0, rate_easy, "e")
            d_normal = get_target("diff_normal", 0.0, rate_normal, "n")
            d_hard = get_target("diff_hard", 2.0, rate_hard, "h")
            d_fc = get_target("diff_fc", 13.0, rate_fc, "f")
            disc = folder_medians.get((table_name, level_str), {}).get("d", 1.0) if c_stats.get("diff_easy", 99.0) >= 99.0 else c_stats.get("disc", c_stats.get("discrimination", 1.0))
            
            out.append({
                "table": table_name,
                "table_str": table_str,
                "level_str": level_str,
                "title": chart.get("title", "Unknown"),
                "d_easy": d_easy,
                "d_normal": d_normal,
                "d_hard": d_hard,
                "d_fc": d_fc,
                "disc": disc,
                "clear_rate": c_stats.get("clear_rate", 0.0),
                "is_estimated": c_stats.get("diff_easy", 99.0) >= 99.0
            })
            
    return out

@app.route("/estimate")
def estimate_page():
    return render_template("estimate.html")

@app.route("/api/estimate", methods=["GET"])
def api_estimate():
    tables = fetch_table_data()
    ir_data = fetch_ir_data()
    estimates = get_all_estimates(ir_data, tables)
    return jsonify({"charts": estimates})

if __name__ == "__main__":
    app.run(debug=True, port=5000)
