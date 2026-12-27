set -e
mkdir -p pages data
cat > package.json <<'EOF'
{
  "name": "bakery-orders",
  "private": true,
  "scripts": { "dev": "node server.js" }
}
EOF
cat > server.js <<'EOF'
const http = require('node:http');
const { ordersPage } = require('./pages/orders');
const { customersPage } = require('./pages/customers');

const routes = { '/orders': ordersPage, '/customers': customersPage };

http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost');
  const page = routes[url.pathname];
  res.writeHead(page ? 200 : 404, { 'content-type': 'text/html; charset=utf-8' });
  res.end(page ? page(url.searchParams) : 'Not found');
}).listen(3000, () => console.log('http://localhost:3000/orders'));
EOF
cat > pages/layout.js <<'EOF'
exports.layout = (title, body) => `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>${title}</title>
<style>
body { font: 16px/1.5 system-ui; margin: 0; color: #2b2118; }
nav { background: #f4e9dc; padding: 12px 24px; }
nav a { margin-right: 16px; color: #7a3e12; }
main { padding: 24px; }
</style>
</head>
<body>
<nav><a href="/orders">Orders</a><a href="/customers">Customers</a></nav>
<main><h1>${title}</h1>${body}</main>
</body>
</html>`;
EOF
cat > pages/orders.js <<'EOF'
const { layout } = require('./layout');
const orders = require('../data/orders.json');

exports.ordersPage = () => layout('Orders', `<ul>${orders
  .map((o) => `<li>${o.id} ${o.customer}: ${o.items.join(', ')} (${o.status}, pick-up ${o.pickup})</li>`)
  .join('')}</ul>`);
EOF
cat > pages/customers.js <<'EOF'
const { layout } = require('./layout');
const orders = require('../data/orders.json');

exports.customersPage = () => layout('Customers', `<ul>${[...new Set(orders.map((o) => o.customer))]
  .map((name) => `<li>${name}</li>`)
  .join('')}</ul>`);
EOF
cat > data/orders.json <<'EOF'
[
  { "id": 1041, "customer": "Cafe Noord", "items": ["20 croissants", "10 baguettes"], "status": "baking", "pickup": "07:00" },
  { "id": 1042, "customer": "J. Smit", "items": ["1 birthday cake"], "status": "new", "pickup": "11:30" },
  { "id": 1043, "customer": "School De Linde", "items": ["60 rolls"], "status": "ready", "pickup": "08:15" },
  { "id": 1044, "customer": "M. Bakker", "items": ["2 rye loaves"], "status": "collected", "pickup": "09:00" },
  { "id": 1045, "customer": "Hotel Duin", "items": ["40 rolls", "15 croissants", "3 tarts"], "status": "new", "pickup": "06:30" }
]
EOF
git init -q -b main
git add .
git -c user.name=dev -c user.email=dev@example.com commit -q -m "Orders and customers pages"
