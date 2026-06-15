document.addEventListener('DOMContentLoaded', () => {
    const btnRefresh = document.getElementById('btn-refresh');
    const msg = document.getElementById('msg');
    let dtEstimate = null;

    async function fetchData() {
        msg.textContent = 'Loading estimate data...';
        msg.style.color = 'var(--accent-primary)';

        try {
            const response = await fetch('/api/estimate');
            if (!response.ok) {
                throw new Error('Server error occurred during fetching.');
            }

            const data = await response.json();
            
            // Build the table markup if it doesn't exist
            const container = document.getElementById('estimates-container');
            container.innerHTML = `
                <div class="filter-controls" style="display: flex; gap: 15px; align-items: center; background: rgba(255,255,255,0.02); padding: 15px; border-radius: 8px; border: 1px solid var(--glass-border); margin-bottom: 20px;">
                    <span style="color: var(--text-secondary); font-weight: 600;">表示する難易度表:</span>
                    <label style="cursor: pointer;"><input type="checkbox" class="cb-table" value="★" checked> 発狂BMS (★)</label>
                    <label style="cursor: pointer;"><input type="checkbox" class="cb-table" value="st" checked> Stella (st)</label>
                    <label style="cursor: pointer;"><input type="checkbox" class="cb-table" value="sl" checked> Satellite (sl)</label>
                </div>
                <table id="estimate-table" class="display nexus-table" style="width: 100%;">
                    <thead>
                        <tr>
                            <th width="10%">レベル</th>
                            <th width="35%">タイトル</th>
                            <th width="9%">EASY推計</th>
                            <th width="9%">NORMAL推計</th>
                            <th width="9%">HARD推計</th>
                            <th width="9%">FC推計</th>
                            <th width="9%">地力度(a)</th>
                            <th width="10%">クリア率</th>
                        </tr>
                    </thead>
                    <tbody id="estimate-body">
                    </tbody>
                </table>
            `;

            const tbody = document.getElementById('estimate-body');
            data.charts.forEach(row => {
                const tr = document.createElement('tr');
                
                // If it's an estimated value (fallback), we can add a subtle marker
                const estMarker = row.is_estimated ? '<span style="color:var(--text-secondary); font-size:0.7em; margin-left:3px;" title="同フォルダ中央値による補完">(補)</span>' : '';
                
                tr.innerHTML = `
                    <td data-sort="${row.table_str}">${row.table_str}</td>
                    <td>${row.title}</td>
                    <td data-sort="${row.d_easy}">★${row.d_easy.toFixed(2)}${estMarker}</td>
                    <td data-sort="${row.d_normal}">★${row.d_normal.toFixed(2)}${estMarker}</td>
                    <td data-sort="${row.d_hard}">★${row.d_hard.toFixed(2)}${estMarker}</td>
                    <td data-sort="${row.d_fc}">★${row.d_fc.toFixed(2)}${estMarker}</td>
                    <td data-sort="${row.disc}">${row.disc.toFixed(2)}</td>
                    <td data-sort="${row.clear_rate}">${(row.clear_rate * 100).toFixed(2)}%</td>
                `;
                tbody.appendChild(tr);
            });

            // Custom DataTables filter for the table type
            $.fn.dataTable.ext.search.push(function(settings, data, dataIndex) {
                if (settings.nTable.id !== 'estimate-table') return true;
                const tableChecked = Array.from(document.querySelectorAll('.cb-table:checked')).map(cb => cb.value);
                let prefix = '';
                if (data[0].startsWith('★')) prefix = '★';
                else if (data[0].startsWith('st')) prefix = 'st';
                else if (data[0].startsWith('sl')) prefix = 'sl';
                
                if (tableChecked.length > 0 && !tableChecked.includes(prefix)) return false;
                if (tableChecked.length === 0) return false;
                return true;
            });

            dtEstimate = $('#estimate-table').DataTable({
                pageLength: 100,
                language: { url: "//cdn.datatables.net/plug-ins/1.13.6/i18n/ja.json" },
                order: [[2, 'asc']], // Sort by d_easy asc
                destroy: true
            });

            document.querySelectorAll('.cb-table').forEach(cb => {
                cb.addEventListener('change', () => {
                    dtEstimate.draw();
                });
            });

            msg.textContent = `Loaded ${data.charts.length} charts.`;
            msg.style.color = 'var(--success)';
            
        } catch (err) {
            msg.textContent = 'Error: ' + err.message;
            msg.style.color = 'var(--error)';
        }
    }

    if (btnRefresh) {
        btnRefresh.addEventListener('click', fetchData);
    }
    fetchData();
});
