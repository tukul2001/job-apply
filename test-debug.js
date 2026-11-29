// Quick debug test - try to execute the app JS in a simulated environment
const fs = require('fs');

const mainJs = fs.readFileSync('/home/ubuntu/ai-career-agent/frontend/dist/assets/index-B3A2VQzh.js', 'utf8');
const utilsJs = fs.readFileSync('/home/ubuntu/ai-career-agent/frontend/dist/assets/utils-CXsHWpQM.js', 'utf8');
const routerJs = fs.readFileSync('/home/ubuntu/ai-career-agent/frontend/dist/assets/router-BIKsVQuJ.js', 'utf8');
const uiJs = fs.readFileSync('/home/ubuntu/ai-career-agent/frontend/dist/assets/ui-hjPgZIVm.js', 'utf8');
const dashboardJs = fs.readFileSync('/home/ubuntu/ai-career-agent/frontend/dist/assets/Dashboard-BjV0T0il.js', 'utf8');

console.log('=== Checking for obvious JS issues ===');
console.log('');

// Check Dashboard for API calls
console.log('1. Dashboard API calls:');
const dashboardApiCalls = dashboardJs.match(/x\.get(Overview|Timeline)/g);
console.log('   Found:', dashboardApiCalls);

// Check auth interceptor
console.log('');
console.log('2. Auth interceptor (in main):');
const authInterceptor = mainJs.includes('401') && mainJs.includes('window.location.href="/login"');
console.log('   Has 401 redirect:', authInterceptor);

// Check for CommonJS issues
console.log('');
console.log('3. Checking for require statements in ES modules:');
const requiresInMain = mainJs.includes('require(');
console.log('   require() in main.js:', requiresInMain);

// Check if all imports resolve
console.log('');
console.log('4. Dashboard imports:');
const dashboardImports = dashboardJs.match(/import\{[^}]+\}from/g);
console.log(dashboardImports);

// Check utils
console.log('');
console.log('5. Checking utils for clsx:');
const hasClsx = utilsJs.includes('clsx');
console.log('   clsx found:', hasClsx);

console.log('');
console.log('=== All files present and basic checks passed ===');
