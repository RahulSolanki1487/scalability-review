// Runs once at process start, not on the request path.
const fs = require('fs');

// PLANTED:FALSEPOS:APP-BLOCK a synchronous read at start-up is fine; the scanner cannot tell it is not on the request path
const config = JSON.parse(fs.readFileSync('./config.json', 'utf8'));

module.exports = config;
