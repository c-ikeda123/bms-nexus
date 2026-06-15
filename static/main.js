document.addEventListener('DOMContentLoaded', () => {
    const btnRefresh = document.getElementById('btn-refresh');
    const msg = document.getElementById('msg');
    
    const tabRecommend = document.getElementById('tab-recommend');
    const tabWeapon = document.getElementById('tab-weapon');
    const recommendView = document.getElementById('recommend-view');
    const weaponView = document.getElementById('weapon-view');
    
    const recommendBody = document.getElementById('recommend-body');
    const weaponBody = document.getElementById('weapon-body');

    let dtRecommend = null;
    let dtWeapon = null;

    async function fetchData() {
        msg.textContent = 'Loading and estimating proficiency...';
        msg.style.color = 'var(--accent-primary)';

        try {
            const limitEl = document.getElementById('table-output-limit');
            const limit = limitEl ? limitEl.value : 0;
            
            const response = await fetch('/api/calculate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ table_output_limit: limit })
            });
            
            if (!response.ok) {
                const errData = await response.json();
                throw new Error(errData.error || 'Server error occurred during calculation.');
            }

            const data = await response.json();
            
            // Populate level checkboxes dynamically
            const levelSet = new Set();
            data.recommend.concat(data.weapon).forEach(row => {
                const lvStr = row[0].replace(/[^0-9]/g, '');
                if (lvStr) levelSet.add(parseInt(lvStr, 10));
            });
            const levels = Array.from(levelSet).sort((a,b) => a - b);
            const container = document.getElementById('level-checkboxes');
            container.innerHTML = '';
            levels.forEach(lv => {
                const lbl = document.createElement('label');
                lbl.style.cursor = 'pointer';
                lbl.innerHTML = `<input type="checkbox" class="cb-level" value="${lv}" checked> ${lv}`;
                container.appendChild(lbl);
            });
            
            // Bind events to new checkboxes
            document.querySelectorAll('.cb-level').forEach(cb => {
                cb.addEventListener('change', () => {
                    if (dtRecommend) dtRecommend.draw();
                    if (dtWeapon) dtWeapon.draw();
                });
            });
            
            if (dtRecommend) { dtRecommend.destroy(); }
            if (dtWeapon) { dtWeapon.destroy(); }
            
            populateTable('recommend-body', data.recommend, false);
            populateTable('weapon-body', data.weapon, true);
            
            // Initialize DataTables
            const dtOptions = {
                pageLength: 50,
                language: { url: "//cdn.datatables.net/plug-ins/1.13.6/i18n/ja.json" },
                destroy: true
            };
            
            dtRecommend = $('#recommend-table').DataTable({
                ...dtOptions,
                order: [[5, 'desc']] // Sort by Probability desc
            });
            
            dtWeapon = $('#weapon-table').DataTable({
                ...dtOptions,
                order: [[3, 'desc']] // Sort by Current Lamp Diff desc
            });
            
            if (data.user_skill !== undefined) {
                const skillDisplay = document.getElementById('user-skill-display');
                const skillValue = document.getElementById('user-skill-value');
                if (skillDisplay && skillValue) {
                    skillDisplay.style.display = 'block';
                    skillValue.textContent = '★' + data.user_skill.toFixed(2);
                }
            }
            
            if (data.db_type !== undefined) {
                const dbTypeDisplay = document.getElementById('db-type-display');
                const dbTypeValue = document.getElementById('db-type-value');
                if (dbTypeDisplay && dbTypeValue) {
                    dbTypeDisplay.style.display = 'block';
                    dbTypeValue.textContent = data.db_type;
                }
            }
            
            msg.textContent = `Analysis Complete! (Parsed ${data.parsed_scores} scores)`;
            msg.style.color = 'var(--success)';
        } catch (err) {
            msg.textContent = 'Error: ' + err.message;
            msg.style.color = 'var(--error)';
        }
    }

    if (btnRefresh) {
        btnRefresh.addEventListener('click', fetchData);
    }
    
    // Auto-load data on startup
    fetchData();

    // Tab switching
    const tabs = [tabRecommend, tabWeapon];
    tabs.forEach(tab => {
        if (tab) {
            tab.addEventListener('click', (e) => {
                tabs.forEach(t => t.classList.remove('active'));
                tab.classList.add('active');
                
                if (tab.id === 'tab-recommend') {
                    document.getElementById('recommend-view').classList.remove('table-invisible');
                    document.getElementById('weapon-view').classList.add('table-invisible');
                    const label = document.getElementById('filter-label-text');
                    if(label) label.textContent = '目標ランプ:';
                    dtRecommend.columns.adjust();
                } else {
                    document.getElementById('recommend-view').classList.add('table-invisible');
                    document.getElementById('weapon-view').classList.remove('table-invisible');
                    const label = document.getElementById('filter-label-text');
                    if(label) label.textContent = '達成ランプ:';
                    dtWeapon.columns.adjust();
                }
            });
        }
    });

    function populateTable(tableBodyId, dataList, isWeapon) {
        const tbody = document.getElementById(tableBodyId);
        if (!tbody) return;
        
        tbody.innerHTML = '';
        dataList.forEach(row => {
            const tr = document.createElement('tr');
            
            let lampText = '';
            let targetText = '';
            switch (row[2]) {
                case 1: lampText = 'EASY'; targetText = 'CLEAR'; break;
                case 2: lampText = 'CLEAR'; targetText = 'HARD'; break;
                case 3: lampText = 'HARD'; targetText = 'FC'; break;
                case 4: lampText = 'FC'; targetText = 'PERFECT'; break;
                default: lampText = 'FAILED'; targetText = 'EASY';
            }

            const tdTable = document.createElement('td');
            tdTable.textContent = row[0]; // Table name
            
            const tdTitle = document.createElement('td');
            tdTitle.textContent = row[1]; // Title
            
            tr.appendChild(tdTable);
            tr.appendChild(tdTitle);
            
            if (!isWeapon) {
                const tdLamp = document.createElement('td');
                tdLamp.textContent = targetText;
                tr.appendChild(tdLamp);
                
                const tdDiff = document.createElement('td');
                tdDiff.setAttribute('data-sort', row[4]);
                tdDiff.textContent = '★' + row[4].toFixed(2);
                tr.appendChild(tdDiff);
                
                const tdDisc = document.createElement('td');
                tdDisc.setAttribute('data-sort', row[5]);
                tdDisc.textContent = row[5].toFixed(2);
                tr.appendChild(tdDisc);
                
                const tdProb = document.createElement('td');
                tdProb.setAttribute('data-sort', row[6]);
                tdProb.textContent = (row[6] * 100).toFixed(2) + '%';
                tr.appendChild(tdProb);
            } else {
                const tdLamp = document.createElement('td');
                tdLamp.textContent = lampText;
                tr.appendChild(tdLamp);
                
                const tdDiff = document.createElement('td');
                tdDiff.setAttribute('data-sort', row[9]);
                tdDiff.textContent = '★' + row[9].toFixed(2);
                tr.appendChild(tdDiff);
                
                const tdDisc = document.createElement('td');
                tdDisc.setAttribute('data-sort', row[5]);
                tdDisc.textContent = row[5].toFixed(2);
                tr.appendChild(tdDisc);
                
                const tdProb = document.createElement('td');
                tdProb.setAttribute('data-sort', row[11]);
                tdProb.textContent = (row[11] * 100).toFixed(2) + '%';
                tr.appendChild(tdProb);
            }
            
            tbody.appendChild(tr);
        });
    }

    // Custom DataTables filter
    $.fn.dataTable.ext.search.push(function(settings, data, dataIndex) {
        const targetChecked = Array.from(document.querySelectorAll('.cb-target:checked')).map(cb => cb.value);
        const colIndex = 2; // Lamp column is always index 2
        
        if (targetChecked.length > 0 && !targetChecked.includes(data[colIndex])) return false;
        if (targetChecked.length === 0) return false;
        
        const tableChecked = Array.from(document.querySelectorAll('.cb-table:checked')).map(cb => cb.value);
        let prefix = '';
        if (data[0].startsWith('★')) prefix = '★';
        else if (data[0].startsWith('st')) prefix = 'st';
        else if (data[0].startsWith('sl')) prefix = 'sl';
        
        if (tableChecked.length > 0 && !tableChecked.includes(prefix)) return false;
        if (tableChecked.length === 0) return false;
        
        const levelChecked = Array.from(document.querySelectorAll('.cb-level:checked')).map(cb => cb.value);
        const levelNum = data[0].replace(/[^0-9]/g, '');
        if (levelChecked.length > 0 && levelNum !== '' && !levelChecked.includes(levelNum)) return false;
        if (levelChecked.length === 0) return false;

        return true;
    });

    // Add event listeners to static checkboxes
    document.querySelectorAll('.cb-table, .cb-target').forEach(cb => {
        cb.addEventListener('change', () => {
            if (dtRecommend) dtRecommend.draw();
            if (dtWeapon) dtWeapon.draw();
        });
    });

    const btnCheckAllLevels = document.getElementById('btn-check-all-levels');
    if (btnCheckAllLevels) {
        btnCheckAllLevels.addEventListener('click', () => {
            document.querySelectorAll('.cb-level').forEach(cb => cb.checked = true);
            if (dtRecommend) dtRecommend.draw();
            if (dtWeapon) dtWeapon.draw();
        });
    }

    const btnUncheckAllLevels = document.getElementById('btn-uncheck-all-levels');
    if (btnUncheckAllLevels) {
        btnUncheckAllLevels.addEventListener('click', () => {
            document.querySelectorAll('.cb-level').forEach(cb => cb.checked = false);
            if (dtRecommend) dtRecommend.draw();
            if (dtWeapon) dtWeapon.draw();
        });
    }

});
