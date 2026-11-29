// Render a small Markdown subset. All document text is escaped before insertion.
function markdownPreview(source, renderImage) {
    const escape = value => value.replace(/[&<>]/g, char => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;'
    })[char]);
    const inline = value => value.split(/(`[^`]+`)/).map(part =>
        part.startsWith('`') && part.endsWith('`') && part.length > 1
            ? '<code>' + escape(part.slice(1, -1)) + '</code>'
            : escape(part).replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    ).join('');
    const cells = line => line.trim().replace(/^\||\|$/g, '').split(/(?<!\\)\|/).map(value => value.trim().replace(/\\\|/g, '|'));
    const divider = line => !!line && line.includes('|') && cells(line).every(cell => /^:?-{3,}:?$/.test(cell));
    const lines = source.replace(/\r\n?/g, '\n').split('\n');
    const html = [];
    let paragraph = [];
    let list = '';
    let fence = '';
    let code = [];

    function flush() {
        if (paragraph.length) html.push('<p>' + inline(paragraph.join(' ')) + '</p>');
        if (list) html.push('</' + list + '>');
        paragraph = [];
        list = '';
    }

    for (let i = 0; i < lines.length; i++) {
        const line = lines[i];
        const marker = /^\s*(`{3,}|~{3,})(.*)$/.exec(line);
        if (fence) {
            if (marker && marker[1].startsWith(fence) && !marker[2].trim()) {
                html.push('<pre><code>' + escape(code.join('\n')) + '</code></pre>');
                fence = '';
                code = [];
            } else {
                code.push(line);
            }
            continue;
        }
        const heading = /^(#{1,6})\s+(.+)$/.exec(line);
        const picture = /^!\[([^\]]*)\]\(([^)]+)\)\s*$/.exec(line.trim());
        const item = /^\s*(?:([-*+])|\d+[.)])\s+(.+)$/.exec(line);
        if (marker) {
            flush();
            fence = marker[1];
        } else if (picture && renderImage) {
            flush();
            html.push(renderImage(picture[1], picture[2]) || '<p>Diagram preview unavailable: ' + escape(picture[1]) + '</p>');
        } else if (heading) {
            flush();
            const level = Math.min(heading[1].length + 2, 6);
            html.push('<h' + level + '>' + inline(heading[2]) + '</h' + level + '>');
        } else if (line.includes('|') && divider(lines[i + 1])) {
            flush();
            const headers = cells(line);
            const row = (values, tag) => '<tr>' + headers.map((_, index) =>
                '<' + tag + '>' + inline(values[index] || '') + '</' + tag + '>'
            ).join('') + '</tr>';
            html.push('<div class="markdown-table"><table><thead>' + row(headers, 'th') + '</thead><tbody>');
            i++;
            while (lines[i + 1]?.includes('|')) html.push(row(cells(lines[++i]), 'td'));
            html.push('</tbody></table></div>');
        } else if (item) {
            const kind = item[1] ? 'ul' : 'ol';
            if (list !== kind) {
                flush();
                list = kind;
                html.push('<' + list + '>');
            }
            html.push('<li>' + inline(item[2]) + '</li>');
        } else {
            if (!line.trim() || list) flush();
            if (line.trim()) paragraph.push(line);
        }
    }
    flush();
    if (fence) html.push('<pre><code>' + escape(code.join('\n')) + '</code></pre>');
    return html.join('');
}
