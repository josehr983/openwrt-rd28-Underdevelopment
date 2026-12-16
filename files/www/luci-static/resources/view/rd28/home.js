'use strict';
'require view';
'require rpc';
'require poll';
'require ui';
'require uci';

/* RD28 "Mi red": a simple home page (devices, usage, Internet, live speed). */

var callSystemInfo = rpc.declare({ object: 'system', method: 'info' });
var callAssoc = rpc.declare({ object: 'iwinfo', method: 'assoclist', params: [ 'device' ], expect: { results: [] } });
var callIwInfo = rpc.declare({ object: 'iwinfo', method: 'info', params: [ 'device' ] });
var callHints = rpc.declare({ object: 'luci-rpc', method: 'getHostHints', expect: { '': {} } });
var callDevice = rpc.declare({ object: 'network.device', method: 'status', params: [ 'name' ] });
var callStatus = rpc.declare({ object: 'rd28', method: 'status' });
var callNames = rpc.declare({ object: 'rd28', method: 'names', expect: { names: {} } });
var callSetName = rpc.declare({ object: 'rd28', method: 'setname', params: [ 'mac', 'name' ] });

var RADIOS = [ { dev: 'phy1-ap0', band: '5 GHz' }, { dev: 'phy0-ap0', band: '2,4 GHz' } ];
var UPLINK = 'lan2';           /* jack to the ISP modem */
var HISTORY = 40;

function fmtBytes(b) {
	if (b == null) return '–';
	var u = [ 'B', 'KB', 'MB', 'GB', 'TB' ], i = 0;
	while (b >= 1000 && i < u.length - 1) { b /= 1000; i++; }
	return (i < 2 ? Math.round(b) : b.toFixed(b < 10 ? 2 : 1)).toString().replace('.', ',') + ' ' + u[i];
}
function fmtRate(bps) {
	if (bps == null) return '–';
	var m = bps / 1e6;
	return (m >= 100 ? Math.round(m) : m.toFixed(1).replace('.', ',')) + ' Mbps';
}
function fmtDuration(s) {
	s = Math.floor(s || 0);
	var d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60);
	if (d) return d + ' d ' + h + ' h';
	if (h) return h + ' h ' + m + ' min';
	if (m) return m + ' min';
	return s + ' s';
}
function fmtMs(v) { return (Number(v) || 0).toFixed(1).replace('.', ',') + ' ms'; }
function quality(sig) {
	if (sig >= -55) return [ 'Excelente', 4 ];
	if (sig >= -65) return [ 'Buena', 3 ];
	if (sig >= -75) return [ 'Regular', 2 ];
	return [ 'Débil', 1 ];
}
function bars(n) {
	return E('span', { 'class': 'rd-bars' }, [ 1, 2, 3, 4 ].map(function(i) {
		return E('i', { 'class': i <= n ? 'on' : '', 'style': 'height:' + (3 + i * 3) + 'px' });
	}));
}
function spark(values, color) {
	var w = 160, h = 34, max = Math.max.apply(null, values.concat([ 1 ]));
	var pts = values.map(function(v, i) {
		return (i * w / (HISTORY - 1)).toFixed(1) + ',' + (h - 2 - v / max * (h - 4)).toFixed(1);
	}).join(' ');
	var NS = 'http://www.w3.org/2000/svg';
	var svg = document.createElementNS(NS, 'svg'), pl = document.createElementNS(NS, 'polyline');
	svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
	svg.setAttribute('class', 'rd-spark');
	svg.setAttribute('preserveAspectRatio', 'none');
	pl.setAttribute('points', pts); pl.setAttribute('fill', 'none');
	pl.setAttribute('stroke', color); pl.setAttribute('stroke-width', '2');
	svg.appendChild(pl);
	return svg;
}

var CSS = '\
.rd-wrap{max-width:1200px;margin:0 auto}\
.rd-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px;margin-bottom:18px}\
.rd-card{background:rgba(127,127,127,.10);border:1px solid rgba(127,127,127,.18);border-radius:14px;padding:16px 18px;position:relative}\
.rd-card h4{margin:0 0 8px;font-size:13px;font-weight:600;opacity:.7;text-transform:uppercase;letter-spacing:.04em}\
.rd-big{font-size:26px;font-weight:700;line-height:1.2}\
.rd-sub{font-size:13px;opacity:.75;margin-top:4px}\
.rd-ok{color:#2dce89}.rd-bad{color:#f5365c}.rd-down{color:#11cdef}.rd-up{color:#a78bfa}\
.rd-spark{width:100%;height:34px;margin-top:6px}\
.rd-sec{display:flex;align-items:baseline;justify-content:space-between;margin:8px 2px 12px}\
.rd-sec h3{margin:0;font-size:18px}\
.rd-dev{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:12px}\
.rd-d{background:rgba(127,127,127,.08);border:1px solid rgba(127,127,127,.16);border-radius:12px;padding:12px 14px}\
.rd-d .top{display:flex;align-items:center;justify-content:space-between;gap:8px}\
.rd-d .name{font-weight:700;font-size:15px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\
.rd-d .tag{font-size:11px;padding:2px 8px;border-radius:10px;background:rgba(94,114,228,.25);white-space:nowrap}\
.rd-d .tag.g24{background:rgba(251,99,64,.25)}.rd-d .tag.lan{background:rgba(127,127,127,.25)}\
.rd-d .row{display:flex;justify-content:space-between;font-size:13px;margin-top:6px;opacity:.85}\
.rd-d .edit{cursor:pointer;opacity:.55;margin-left:6px;font-size:13px}.rd-d .edit:hover{opacity:1}\
.rd-bars{display:inline-flex;align-items:flex-end;gap:2px;margin-right:6px;vertical-align:middle}\
.rd-bars i{display:inline-block;width:4px;background:rgba(127,127,127,.35);border-radius:1px}.rd-bars i.on{background:#2dce89}\
.rd-muted{opacity:.6;font-size:13px}\
.rd-act{color:#2dce89;font-weight:600}';

return view.extend({
	prev: {},               /* mac -> {rx, tx, t} for per-device speed */
	upPrev: null,
	histDown: [], histUp: [],
	names: {},

	load: function() {
		return Promise.all([ uci.load('network'), L.resolveDefault(callNames(), {}) ]);
	},

	poll: function() {
		var self = this;
		return Promise.all([
			L.resolveDefault(callSystemInfo(), {}),
			L.resolveDefault(callStatus(), {}),
			L.resolveDefault(callHints(), {}),
			L.resolveDefault(callDevice(UPLINK), {}),
			Promise.all(RADIOS.map(function(r) { return L.resolveDefault(callAssoc(r.dev), []); })),
			Promise.all(RADIOS.map(function(r) { return L.resolveDefault(callIwInfo(r.dev), {}); }))
		]).then(function(d) { self.render2(d); });
	},

	editName: function(mac, current) {
		var self = this;
		var input = E('input', { 'type': 'text', 'class': 'cbi-input-text', 'value': current || '', 'maxlength': 32, 'style': 'width:100%' });
		ui.showModal(_('Nombre del equipo'), [
			E('p', {}, _('Ponle un nombre para reconocerlo (por ejemplo, “TV sala” o “iPhone de José”). Déjalo vacío para borrarlo.')),
			input,
			E('div', { 'class': 'right', 'style': 'margin-top:12px' }, [
				E('button', { 'class': 'btn', 'click': ui.hideModal }, _('Cancelar')), ' ',
				E('button', { 'class': 'btn cbi-button-action', 'click': function() {
					callSetName(mac, input.value.trim()).then(function() {
						return callNames();
					}).then(function(n) { self.names = n || {}; ui.hideModal(); self.poll(); });
				} }, _('Guardar'))
			])
		]);
		input.focus();
	},

	devCard: function(dv) {
		var self = this;
		var label = this.names[dv.mac] || (dv.priv ? _('Dispositivo (MAC privada)') : _('Dispositivo')) ;
		var tagCls = dv.band == '5 GHz' ? 'tag' : dv.band == '2,4 GHz' ? 'tag g24' : 'tag lan';
		var rows = [];
		if (dv.signal != null) {
			var q = quality(dv.signal);
			rows.push(E('div', { 'class': 'row' }, [ E('span', {}, [ bars(q[1]), q[0] + ' (' + dv.signal + ' dBm)' ]), E('span', {}, _('Enlace') + ' ' + Math.round(dv.link / 1000) + ' Mbps') ]));
			rows.push(E('div', { 'class': 'row' }, [ E('span', {}, _('Conectado') + ' ' + fmtDuration(dv.conn)), E('span', {}, dv.ip || '') ]));
			rows.push(E('div', { 'class': 'row' }, [ E('span', {}, '↓ ' + fmtBytes(dv.down) + '  ↑ ' + fmtBytes(dv.up)), E('span', { 'class': (dv.rateDown + dv.rateUp) > 2e5 ? 'rd-act' : 'rd-muted' }, '↓ ' + fmtRate(dv.rateDown) + ' ↑ ' + fmtRate(dv.rateUp)) ]));
		} else {
			rows.push(E('div', { 'class': 'row' }, [ E('span', { 'class': 'rd-muted' }, _('Por cable o en otra red Wi‑Fi')), E('span', {}, dv.ip || '') ]));
		}
		return E('div', { 'class': 'rd-d' }, [
			E('div', { 'class': 'top' }, [
				E('span', { 'class': 'name', 'title': dv.mac }, [ label,
					E('span', { 'class': 'edit', 'title': _('Cambiar nombre'), 'click': function() { self.editName(dv.mac, self.names[dv.mac]); } }, '✎') ]),
				E('span', { 'class': tagCls }, dv.band)
			])
		].concat(rows));
	},

	render2: function(d) {
		var sys = d[0], st = d[1], hints = d[2], up = d[3], assoc = d[4], info = d[5];
		var now = Date.now() / 1000, self = this;

		/* live Internet speed from the uplink jack counters */
		var s = up.statistics || {}, rateDown = 0, rateUp = 0;
		if (this.upPrev && s.rx_bytes != null) {
			var dt = now - this.upPrev.t;
			if (dt > 0) {
				rateDown = Math.max(0, (s.rx_bytes - this.upPrev.rx) * 8 / dt);
				rateUp = Math.max(0, (s.tx_bytes - this.upPrev.tx) * 8 / dt);
			}
		}
		if (s.rx_bytes != null) this.upPrev = { rx: s.rx_bytes, tx: s.tx_bytes, t: now };
		this.histDown.push(rateDown); this.histUp.push(rateUp);
		while (this.histDown.length > HISTORY) { this.histDown.shift(); this.histUp.shift(); }

		/* devices */
		var devs = [], seen = {};
		var ipOf = function(mac) { var h = hints[mac.toUpperCase()] || hints[mac.toLowerCase()] || {}; return (h.ipaddrs || [])[0]; };
		RADIOS.forEach(function(r, i) {
			(assoc[i] || []).forEach(function(a) {
				var mac = a.mac.toLowerCase(), p = self.prev[mac], rd = 0, ru = 0;
				var down = a.tx ? a.tx.bytes : 0, upb = a.rx ? a.rx.bytes : 0;
				if (p && now > p.t) { rd = Math.max(0, (down - p.down) * 8 / (now - p.t)); ru = Math.max(0, (upb - p.up) * 8 / (now - p.t)); }
				self.prev[mac] = { down: down, up: upb, t: now };
				seen[mac] = true;
				devs.push({ mac: mac, band: r.band, signal: a.signal, link: (a.tx && a.tx.rate) || 0, conn: a.connected_time,
					down: down, up: upb, rateDown: rd, rateUp: ru, ip: ipOf(mac), priv: (parseInt(mac.substr(0, 2), 16) & 2) != 0 });
			});
		});
		var gw = st.gateway || '', own = {};
		L.toArray(uci.get('network', 'lan', 'ipaddr')).forEach(function(a) { own[String(a).split('/')[0]] = true; });
		Object.keys(hints).forEach(function(m) {
			var mac = m.toLowerCase(), h = hints[m], ip = (h.ipaddrs || [])[0];
			if (seen[mac] || !ip || ip == gw || own[ip]) return;
			devs.push({ mac: mac, band: _('Red'), ip: ip, priv: (parseInt(mac.substr(0, 2), 16) & 2) != 0 });
		});
		devs.sort(function(a, b) {
			var wa = a.signal != null ? 1 : 0, wb = b.signal != null ? 1 : 0;
			if (wa != wb) return wb - wa;
			return ((b.rateDown || 0) + (b.rateUp || 0)) - ((a.rateDown || 0) + (a.rateUp || 0)) || (b.down || 0) - (a.down || 0);
		});
		var nWifi = devs.filter(function(x) { return x.signal != null; }).length;
		var n5 = (assoc[0] || []).length, n24 = (assoc[1] || []).length;

		var mem = sys.memory || {}, memUsed = mem.total ? Math.round(100 * (mem.total - (mem.available || mem.free)) / mem.total) : 0;

		var cards = E('div', { 'class': 'rd-grid' }, [
			E('div', { 'class': 'rd-card' }, [ E('h4', {}, _('Internet')),
				E('div', { 'class': 'rd-big ' + (st.internet ? 'rd-ok' : 'rd-bad') }, st.internet ? _('Conectado') : _('Sin conexión')),
				E('div', { 'class': 'rd-sub' }, st.internet ? _('Latencia') + ' ' + fmtMs(st.internet_ms) + (st.gateway_ok ? ' · ' + _('módem') + ' ' + fmtMs(st.gateway_ms) : '') : (st.gateway_ok ? _('El módem responde, pero no hay salida a Internet') : _('No responde el módem'))) ]),
			E('div', { 'class': 'rd-card' }, [ E('h4', {}, _('Velocidad ahora')),
				E('div', { 'class': 'rd-big' }, [ E('span', { 'class': 'rd-down' }, '↓ ' + fmtRate(rateDown)), '  ', E('span', { 'class': 'rd-up', 'style': 'font-size:18px' }, '↑ ' + fmtRate(rateUp)) ]),
				spark(this.histDown, '#11cdef'), spark(this.histUp, '#a78bfa') ]),
			E('div', { 'class': 'rd-card' }, [ E('h4', {}, _('Equipos conectados')),
				E('div', { 'class': 'rd-big' }, String(nWifi)),
				E('div', { 'class': 'rd-sub' }, 'Wi‑Fi 5 GHz: ' + n5 + ' · 2,4 GHz: ' + n24) ]),
			E('div', { 'class': 'rd-card' }, [ E('h4', {}, _('Router')),
				E('div', { 'class': 'rd-big' }, _('Encendido') + ' ' + fmtDuration(sys.uptime)),
				E('div', { 'class': 'rd-sub' }, 'CPU ' + (st.cpu || 0) + ' % · RAM ' + memUsed + ' % · ' + (st.temp || 0) + ' °C') ])
		]);

		var nets = RADIOS.map(function(r, i) {
			var inf = info[i] || {};
			return E('span', { 'style': 'margin-right:18px' }, [ E('b', {}, (inf.ssid || '–')), ' · ' + r.band + ' · ' + _('canal') + ' ' + (inf.channel || '–') ]);
		});

		var body = E('div', { 'class': 'rd-wrap' }, [
			E('style', {}, CSS),
			cards,
			E('div', { 'class': 'rd-sec' }, [ E('h3', {}, _('Equipos')), E('span', { 'class': 'rd-muted' }, _('Toca ✎ para ponerle nombre a un equipo')) ]),
			E('div', { 'class': 'rd-dev' }, devs.map(function(x) { return self.devCard(x); })),
			E('div', { 'class': 'rd-sec', 'style': 'margin-top:22px' }, [ E('h3', {}, _('Uso de Internet')),
				E('span', { 'class': 'rd-muted' }, _('desde que se encendió el router')) ]),
			E('div', { 'class': 'rd-grid' }, [
				E('div', { 'class': 'rd-card' }, [ E('h4', {}, _('Descargado')), E('div', { 'class': 'rd-big rd-down' }, fmtBytes(s.rx_bytes)) ]),
				E('div', { 'class': 'rd-card' }, [ E('h4', {}, _('Subido')), E('div', { 'class': 'rd-big rd-up' }, fmtBytes(s.tx_bytes)) ]),
				E('div', { 'class': 'rd-card' }, [ E('h4', {}, _('Redes Wi‑Fi')), E('div', { 'class': 'rd-sub' }, nets) ])
			])
		]);

		var root = document.getElementById('rd28-root');
		if (root) { root.innerHTML = ''; root.appendChild(body); }
	},

	render: function(data) {
		this.names = data[1] || {};
		var root = E('div', { 'id': 'rd28-root' }, E('p', { 'class': 'spinning' }, _('Cargando…')));
		var self = this;
		window.setTimeout(function() { self.poll(); poll.add(L.bind(self.poll, self), 3); }, 0);
		return E([], [ E('h2', {}, _('Mi red')), root ]);
	},

	handleSave: null,
	handleSaveApply: null,
	handleReset: null
});
