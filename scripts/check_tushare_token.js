#!/usr/bin/env node

/**
 * Tushare Token 验证脚本
 * 用途：检查Token有效性、积分等级、权限范围
 */

const https = require('https');

const TOKEN = process.argv[2] || 'ade994e26a714f24e555192c8a88254b5327fb86eb357f73a637f4bf';

console.log('========================================');
console.log('Tushare Pro Token 验证');
console.log('========================================\n');

// Tushare API调用函数
function callTushareAPI(apiName, params = {}, fields = '') {
  return new Promise((resolve, reject) => {
    const postData = JSON.stringify({
      api_name: apiName,
      token: TOKEN,
      params: params,
      fields: fields
    });

    const options = {
      hostname: 'api.tushare.pro',
      port: 443,
      path: '/',
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Content-Length': Buffer.byteLength(postData)
      }
    };

    const req = https.request(options, (res) => {
      let data = '';

      res.on('data', (chunk) => {
        data += chunk;
      });

      res.on('end', () => {
        try {
          const response = JSON.parse(data);
          resolve(response);
        } catch (error) {
          reject(new Error('解析响应失败: ' + error.message));
        }
      });
    });

    req.on('error', (error) => {
      reject(error);
    });

    req.write(postData);
    req.end();
  });
}

// 测试1: 验证Token基本可用性
async function testTokenValidity() {
  console.log('📝 测试1: Token基本验证');
  console.log('------------------------------------------');

  try {
    const response = await callTushareAPI('stock_basic', { list_status: 'L' }, 'ts_code,symbol,name');

    if (response.code === 0) {
      console.log('✅ Token有效！');
      console.log(`✅ 成功获取 ${response.data.items.length} 条股票数据`);
      return true;
    } else if (response.code === -2001) {
      console.log('❌ Token无效或已过期');
      console.log(`   错误信息: ${response.msg}`);
      return false;
    } else if (response.code === -2002) {
      console.log('⚠️  Token有效但积分不足');
      console.log(`   错误信息: ${response.msg}`);
      return false;
    } else {
      console.log(`⚠️  返回异常: ${response.msg}`);
      return false;
    }
  } catch (error) {
    console.log(`❌ 调用失败: ${error.message}`);
    return false;
  }
}

// 测试2: 检查积分等级（通过尝试调用不同权限的接口）
async function testPermissionLevel() {
  console.log('\n📊 测试2: 权限等级检测');
  console.log('------------------------------------------');

  const tests = [
    {
      name: 'Level 0 - 基础行情',
      api: 'daily',
      params: { ts_code: '000001.SZ', start_date: '20240101', end_date: '20241231' },
      fields: 'ts_code,trade_date,close',
      requiredPoints: 120
    },
    {
      name: 'Level 1 - 财务数据',
      api: 'income',
      params: { ts_code: '000001.SZ', period: '20231231' },
      fields: 'ts_code,end_date,revenue,n_income',
      requiredPoints: 2000
    },
    {
      name: 'Level 1 - 分红数据',
      api: 'dividend',
      params: { ts_code: '000001.SZ' },
      fields: 'ts_code,div_proc,cash_div',
      requiredPoints: 2000
    },
    {
      name: 'Level 2 - 现金流量表',
      api: 'cashflow',
      params: { ts_code: '000001.SZ', period: '20231231' },
      fields: 'ts_code,end_date,n_cashflow_act',
      requiredPoints: 5000
    }
  ];

  let maxLevel = 'Level 0 (120-2000分)';
  let estimatedPoints = '120-2000';

  for (const test of tests) {
    try {
      const response = await callTushareAPI(test.api, test.params, test.fields);

      if (response.code === 0) {
        console.log(`✅ ${test.name}: 可访问`);
        if (test.requiredPoints >= 5000) {
          maxLevel = 'Level 2+ (5000分以上)';
          estimatedPoints = '5000+';
        } else if (test.requiredPoints >= 2000) {
          maxLevel = 'Level 1 (2000-5000分)';
          estimatedPoints = '2000-5000';
        }
      } else if (response.code === -2002) {
        console.log(`⚠️  ${test.name}: 积分不足（需要${test.requiredPoints}分）`);
        break;
      } else {
        console.log(`⚠️  ${test.name}: ${response.msg}`);
      }

      // 避免触发频率限制
      await new Promise(resolve => setTimeout(resolve, 300));
    } catch (error) {
      console.log(`❌ ${test.name}: 调用失败 - ${error.message}`);
    }
  }

  return { level: maxLevel, points: estimatedPoints };
}

// 测试3: 检查API调用频率限制
async function testRateLimit() {
  console.log('\n⏱️  测试3: API调用频率检测');
  console.log('------------------------------------------');

  const startTime = Date.now();
  let successCount = 0;
  let failCount = 0;

  // 快速调用10次
  const promises = [];
  for (let i = 0; i < 10; i++) {
    promises.push(
      callTushareAPI('stock_basic', { list_status: 'L' }, 'ts_code,name')
        .then(() => successCount++)
        .catch(() => failCount++)
    );
  }

  await Promise.all(promises);
  const duration = Date.now() - startTime;

  console.log(`✅ 成功: ${successCount}次, 失败: ${failCount}次`);
  console.log(`⏱️  耗时: ${duration}ms`);

  if (failCount > 0) {
    console.log('⚠️  部分请求失败，可能触发频率限制');
  } else {
    console.log('✅ 频率限制正常');
  }

  return { success: successCount, failed: failCount, duration };
}

// 测试4: 检查关键数据可用性（针对项目需求）
async function testProjectRequirements() {
  console.log('\n🎯 测试4: 项目需求数据可用性');
  console.log('------------------------------------------');

  const requirements = [
    {
      name: '股票基础信息',
      test: async () => {
        const res = await callTushareAPI('stock_basic', { list_status: 'L' }, 'ts_code,name,industry');
        return res.code === 0;
      }
    },
    {
      name: '财务报表数据（近5年）',
      test: async () => {
        const res = await callTushareAPI('income',
          { ts_code: '601398.SH', start_date: '20190101', end_date: '20241231' },
          'ts_code,end_date,revenue,n_income'
        );
        return res.code === 0 && res.data && res.data.items && res.data.items.length > 0;
      }
    },
    {
      name: '现金流量数据',
      test: async () => {
        const res = await callTushareAPI('cashflow',
          { ts_code: '601398.SH', period: '20231231' },
          'ts_code,end_date,n_cashflow_act,c_paid_invest'
        );
        return res.code === 0;
      }
    },
    {
      name: '分红历史数据',
      test: async () => {
        const res = await callTushareAPI('dividend',
          { ts_code: '601398.SH' },
          'ts_code,div_proc,cash_div'
        );
        return res.code === 0;
      }
    },
    {
      name: '最新行情数据',
      test: async () => {
        const res = await callTushareAPI('daily',
          { ts_code: '601398.SH', start_date: '20241201', end_date: '20241231' },
          'ts_code,trade_date,close'
        );
        return res.code === 0;
      }
    }
  ];

  const results = [];
  for (const req of requirements) {
    try {
      const passed = await req.test();
      console.log(`${passed ? '✅' : '❌'} ${req.name}: ${passed ? '可用' : '不可用'}`);
      results.push({ name: req.name, passed });

      // 避免频率限制
      await new Promise(resolve => setTimeout(resolve, 300));
    } catch (error) {
      console.log(`❌ ${req.name}: 测试失败`);
      results.push({ name: req.name, passed: false });
    }
  }

  const passedCount = results.filter(r => r.passed).length;
  const totalCount = results.length;

  return { passed: passedCount, total: totalCount, results };
}

// 主函数
async function main() {
  console.log(`🔑 检查Token: ${TOKEN.substring(0, 8)}...${TOKEN.substring(TOKEN.length - 8)}\n`);

  // 测试1: 基本验证
  const isValid = await testTokenValidity();
  if (!isValid) {
    console.log('\n❌ Token验证失败，请检查Token是否正确或已过期');
    process.exit(1);
  }

  // 测试2: 权限等级
  const { level, points } = await testPermissionLevel();

  // 测试3: 频率限制
  await testRateLimit();

  // 测试4: 项目需求
  const projectTest = await testProjectRequirements();

  // 总结报告
  console.log('\n');
  console.log('========================================');
  console.log('📋 检测总结报告');
  console.log('========================================');
  console.log(`✅ Token状态: 有效`);
  console.log(`📊 权限等级: ${level}`);
  console.log(`💰 估计积分: ${points}分`);
  console.log(`🎯 项目需求: ${projectTest.passed}/${projectTest.total} 项可用\n`);

  // 项目适用性评估
  console.log('📝 项目适用性评估:');
  console.log('------------------------------------------');

  if (level.includes('Level 2')) {
    console.log('✅✅ 完全满足项目需求！');
    console.log('   - MVP阶段: ✅ 可以开始');
    console.log('   - 完整版: ✅ 可以开始');
    console.log('   - 推荐: 立即启动项目开发');
  } else if (level.includes('Level 1')) {
    console.log('✅ 满足项目基本需求');
    console.log('   - MVP阶段: ✅ 可以开始');
    console.log('   - 完整版: ✅ 可以开始');
    console.log('   - 建议: 继续积累积分至5000+获得更好体验');
  } else {
    console.log('⚠️  积分不足，建议提升至2000+');
    console.log('   - MVP阶段: ⚠️  可能受限');
    console.log('   - 完整版: ❌ 无法启动');
    console.log('   - 建议: 通过签到/发文/购买提升积分');
  }

  console.log('\n🔐 安全提醒:');
  console.log('------------------------------------------');
  console.log('⚠️  您的Token已在此暴露，建议操作:');
  console.log('   1. 访问 https://tushare.pro/user/token');
  console.log('   2. 点击"重置Token"');
  console.log('   3. 更新项目.env文件中的TUSHARE_TOKEN');
  console.log('');
}

main().catch(error => {
  console.error('\n❌ 程序执行出错:', error.message);
  process.exit(1);
});
