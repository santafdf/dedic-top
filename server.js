const express = require('express');
const bodyParser = require('body-parser');
const session = require('express-session');
const path = require('path');
const { v4: uuidv4 } = require('uuid');

const app = express();
const PORT = process.env.PORT || 3000;

// Настройка движка шаблонов
app.set('view engine', 'ejs');
app.set('views', path.join(__dirname, 'views'));

// Middleware
app.use(bodyParser.urlencoded({ extended: true }));
app.use(bodyParser.json());
app.use(express.static(path.join(__dirname, 'public')));

// Сессии для корзины
app.use(session({
  secret: 'minecraft-shop-secret',
  resave: false,
  saveUninitialized: true,
  cookie: { secure: false }
}));

// Mock данные серверов
const servers = [
  {
    id: 1,
    name: 'SkyBlock Paradise',
    description: 'Лучший SkyBlock сервер с уникальными островами и квестами',
    price: 299,
    type: 'SkyBlock',
    players: '200+',
    version: '1.20.1',
    image: '/images/skyblock.jpg',
    features: ['Кастомные острова', 'Система квестов', 'Магазин', 'PvP арена']
  },
  {
    id: 2,
    name: 'Survival Kingdom',
    description: 'Классический выживание с защитой территорий и экономикой',
    price: 199,
    type: 'Survival',
    players: '150+',
    version: '1.20.1',
    image: '/images/survival.jpg',
    features: ['Защита территорий', 'Экономика', 'Клановые войны', 'Ранги']
  },
  {
    id: 3,
    name: 'Creative World',
    description: 'Креативный сервер для строительства и творчества',
    price: 149,
    type: 'Creative',
    players: '100+',
    version: '1.20.1',
    image: '/images/creative.jpg',
    features: ['Неограниченные ресурсы', 'WorldEdit', 'Плоты', 'Конкурсы']
  },
  {
    id: 4,
    name: 'Prison Empire',
    description: 'Тюремный сервер с системой рангов и шахтами',
    price: 249,
    type: 'Prison',
    players: '180+',
    version: '1.20.1',
    image: '/images/prison.jpg',
    features: ['Система рангов', 'Шахты', 'Банды', 'PvP зоны']
  },
  {
    id: 5,
    name: 'Faction Wars',
    description: 'Фракционный сервер с войнами и рейдами',
    price: 349,
    type: 'Factions',
    players: '250+',
    version: '1.20.1',
    image: '/images/factions.jpg',
    features: ['Фракции', 'Войны', 'Рейды', 'Кастомное оружие']
  },
  {
    id: 6,
    name: 'Mini-Games Hub',
    description: 'Сервер с множеством мини-игр и развлечений',
    price: 179,
    type: 'Mini-Games',
    players: '300+',
    version: '1.20.1',
    image: '/images/minigames.jpg',
    features: ['BedWars', 'SkyWars', 'Murder Mystery', 'Parkour']
  }
];

// Маршруты
app.get('/', (req, res) => {
  res.render('index', { servers: servers.slice(0, 3) });
});

app.get('/servers', (req, res) => {
  const { type, search } = req.query;
  let filteredServers = servers;
  
  if (type && type !== 'all') {
    filteredServers = servers.filter(server => server.type.toLowerCase() === type.toLowerCase());
  }
  
  if (search) {
    filteredServers = filteredServers.filter(server => 
      server.name.toLowerCase().includes(search.toLowerCase()) ||
      server.description.toLowerCase().includes(search.toLowerCase())
    );
  }
  
  res.render('servers', { 
    servers: filteredServers, 
    currentType: type || 'all',
    searchQuery: search || ''
  });
});

app.get('/server/:id', (req, res) => {
  const serverId = parseInt(req.params.id);
  const server = servers.find(s => s.id === serverId);
  
  if (!server) {
    return res.status(404).render('404');
  }
  
  res.render('server-detail', { server });
});

app.get('/cart', (req, res) => {
  const cart = req.session.cart || [];
  const cartItems = cart.map(item => {
    const server = servers.find(s => s.id === item.serverId);
    return { ...server, quantity: item.quantity };
  });
  
  const total = cartItems.reduce((sum, item) => sum + (item.price * item.quantity), 0);
  
  res.render('cart', { cartItems, total });
});

app.post('/add-to-cart', (req, res) => {
  const { serverId } = req.body;
  const id = parseInt(serverId);
  
  if (!req.session.cart) {
    req.session.cart = [];
  }
  
  const existingItem = req.session.cart.find(item => item.serverId === id);
  
  if (existingItem) {
    existingItem.quantity += 1;
  } else {
    req.session.cart.push({ serverId: id, quantity: 1 });
  }
  
  res.json({ success: true, message: 'Сервер добавлен в корзину!' });
});

app.post('/remove-from-cart', (req, res) => {
  const { serverId } = req.body;
  const id = parseInt(serverId);
  
  if (req.session.cart) {
    req.session.cart = req.session.cart.filter(item => item.serverId !== id);
  }
  
  res.json({ success: true });
});

app.post('/update-cart', (req, res) => {
  const { serverId, quantity } = req.body;
  const id = parseInt(serverId);
  const qty = parseInt(quantity);
  
  if (req.session.cart) {
    const item = req.session.cart.find(item => item.serverId === id);
    if (item) {
      if (qty > 0) {
        item.quantity = qty;
      } else {
        req.session.cart = req.session.cart.filter(item => item.serverId !== id);
      }
    }
  }
  
  res.json({ success: true });
});

app.get('/checkout', (req, res) => {
  const cart = req.session.cart || [];
  
  if (cart.length === 0) {
    return res.redirect('/cart');
  }
  
  const cartItems = cart.map(item => {
    const server = servers.find(s => s.id === item.serverId);
    return { ...server, quantity: item.quantity };
  });
  
  const total = cartItems.reduce((sum, item) => sum + (item.price * item.quantity), 0);
  
  res.render('checkout', { cartItems, total });
});

app.post('/checkout', (req, res) => {
  const { name, email, payment } = req.body;
  const cart = req.session.cart || [];
  
  if (cart.length === 0) {
    return res.redirect('/cart');
  }
  
  // Здесь можно добавить логику обработки платежа
  
  // Очищаем корзину после покупки
  req.session.cart = [];
  
  res.render('success', { name });
});

// 404 страница
app.use((req, res) => {
  res.status(404).render('404');
});

app.listen(PORT, () => {
  console.log(`Сервер запущен на порту ${PORT}`);
  console.log(`Откройте http://localhost:${PORT} в браузере`);
});