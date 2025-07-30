const express = require('express');
const path = require('path');

const app = express();
const PORT = process.env.PORT || 3000;

// Настройка EJS
app.set('view engine', 'ejs');
app.set('views', path.join(__dirname, 'views'));

// Папка для статики
app.use(express.static(path.join(__dirname, 'public')));

// Пример данных серверов Minecraft
const servers = [
  {
    name: 'SkyBlock',
    description: 'Уникальный SkyBlock сервер с квестами и экономикой!',
    price: 299,
    image: '/img/skyblock.jpg'
  },
  {
    name: 'Anarchy',
    description: 'Без правил, только выживание!',
    price: 199,
    image: '/img/anarchy.jpg'
  },
  {
    name: 'MiniGames',
    description: 'Множество мини-игр для весёлой компании.',
    price: 249,
    image: '/img/minigames.jpg'
  }
];

// Главная страница
app.get('/', (req, res) => {
  res.render('index', { servers });
});

app.listen(PORT, () => {
  console.log(`Сайт магазина серверов Minecraft запущен на http://localhost:${PORT}`);
});