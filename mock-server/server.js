import http from 'http';

const PORT = process.env.PORT || 8080;

// Helper to simulate realistic network latency
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

let requestCount = 0;

const server = http.createServer(async (req, res) => {
  requestCount++;
  const url = new URL(req.url, `http://${req.headers.host}`);

  // Set standard JSON headers
  res.setHeader('Content-Type', 'application/json');
  res.setHeader('X-Response-Time-Engine', 'JMeter-Mock-SLA');

  try {
    if (req.method === 'GET' && url.pathname === '/api/health') {
      await sleep(15 + Math.random() * 20); // 15-35ms
      res.writeHead(200);
      return res.end(JSON.stringify({ status: 'HEALTHY', uptime: process.uptime() }));
    }

    if (req.method === 'POST' && url.pathname === '/api/auth/login') {
      let body = '';
      for await (const chunk of req) body += chunk;
      await sleep(50 + Math.random() * 60); // 50-110ms

      res.writeHead(200);
      return res.end(
        JSON.stringify({
          token: `jwt_token_${Date.now()}_${Math.random().toString(36).substring(7)}`,
          expiresIn: 3600,
          tokenType: 'Bearer',
        })
      );
    }

    if (req.method === 'GET' && url.pathname === '/api/products') {
      await sleep(70 + Math.random() * 80); // 70-150ms
      const authHeader = req.headers['authorization'];
      
      res.writeHead(200);
      return res.end(
        JSON.stringify({
          authenticated: !!authHeader,
          catalog: [
            { id: 'PROD-101', name: 'Cloud Infrastructure License', price: 1200 },
            { id: 'PROD-102', name: 'API Gateway Subscription', price: 450 },
            { id: 'PROD-103', name: 'Database Read Replica', price: 780 },
          ],
          totalItems: 3,
        })
      );
    }

    if (req.method === 'POST' && url.pathname === '/api/cart/checkout') {
      let body = '';
      for await (const chunk of req) body += chunk;
      await sleep(90 + Math.random() * 110); // 90-200ms

      res.writeHead(201);
      return res.end(
        JSON.stringify({
          orderId: `ORD-${Date.now()}`,
          status: 'PROCESSED',
          timestamp: new Date().toISOString(),
          slaValidation: 'PASS',
        })
      );
    }

    // 404 Fallback
    res.writeHead(404);
    res.end(JSON.stringify({ error: 'Endpoint Not Found', path: url.pathname }));
  } catch (err) {
    res.writeHead(500);
    res.end(JSON.stringify({ error: 'Server Internal Fault', details: err.message }));
  }
});

server.listen(PORT, () => {
  console.log(`🚀 JMeter Mock Microservice Server listening on http://localhost:${PORT}`);
  console.log(`Endpoints available: /api/health, /api/auth/login, /api/products, /api/cart/checkout`);
});

// Graceful termination
process.on('SIGTERM', () => server.close());
process.on('SIGINT', () => server.close());
