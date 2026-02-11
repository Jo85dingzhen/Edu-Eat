# CampusFeeds - 快速入门指南 (Quick Start)

## 🎯 项目完成状态

✅ **后端完成**
- FastAPI 应用 (`backend/main.py`)
- PostgreSQL 数据库 schema (`backend/schema.sql`)
- Mock AI 事件解析器
- 6个 RESTful API 端点
- 5个示例事件数据

✅ **前端完成**
- Flutter 应用框架 (`frontend/lib/main.dart`)
- 自定义 "Hunger-Driven" 主题
- EventCard 组件（核心UI）
- 首页屏幕（HomeScreen）
- 事件管理 Provider
- API 服务客户端
- 搜索和过滤功能

✅ **配置完成**
- Pencil MCP 已配置
- 项目配置文件 (`project.json`)
- 环境变量示例 (`.env.example`)
- 完整文档 (`README.md`)

---

## 🚀 启动后端

### 第一步：安装依赖
```bash
cd backend
pip install -r requirements.txt
```

### 第二步：设置数据库
```bash
# 创建数据库
createdb campusfeeds

# 加载 schema
psql campusfeeds < schema.sql
```

### 第三步：运行服务器
```bash
python main.py
```

**结果：** 服务器运行在 http://localhost:8000

**测试 API：** 访问 http://localhost:8000/docs

---

## 📱 启动前端

### 第一步：获取依赖
```bash
cd frontend
flutter pub get
```

### 第二步：运行应用
```bash
flutter run
```

**支持平台：** Android, iOS, Web, Windows, macOS

---

## 📋 API 端点总结

| 方法 | 端点 | 功能 |
|------|------|------|
| GET | `/events` | 获取所有事件 |
| GET | `/events/{id}` | 获取单个事件 |
| GET | `/events/filter/by-tag` | 按标签过滤 |
| POST | `/analyze` | 分析事件文本 |
| GET | `/health` | 健康检查 |
| GET | `/stats` | 统计信息 |

---

## 🧪 测试示例

### 测试 Mock AI 解析器
```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "description": "Free pizza for all grad students at the ML seminar. Vegetarian options available."
  }'
```

**响应：**
```json
{
  "has_free_food": true,
  "food_tier": "Full Meal",
  "food_items": ["Pizza"],
  "tags": ["Vegetarian", "PhD Students Only", "Academic Event"]
}
```

### 获取所有事件
```bash
curl http://localhost:8000/events
```

### 按食品级别过滤
```bash
curl "http://localhost:8000/events?food_tier=Full%20Meal"
```

---

## 🎨 UI 组件说明

### EventCard 组件结构
```
┌─────────────────────────────────┐
│ 🍕 Pizza & More    [Full Meal]  │
│ Sennott Square • 0.2 mi         │
│ ┌──────────────────────────────┐│
│ │ Vegetarian | PhD Only | Acad ││
│ └──────────────────────────────┘│
│ Computer Vision Seminar         │
└─────────────────────────────────┘
```

### 颜色编码
- 🟢 **绿色** - 饮食标签 (Vegetarian, Vegan, Gluten-Free)
- 🔴 **红色** - 限制标签 (PhD Students Only, Faculty Only)
- 🔵 **蓝色** - 公开访问 (Public Open)
- 🟣 **紫色** - 事件类型 (Academic, Organization, Competition)

---

## 📊 数据库视图

### upcoming_free_food_events
显示接下来7天内有免费食物的事件

### events_by_food_tier
按食品级别分组的事件统计

---

## 🔧 配置文件

### .env
```
DATABASE_URL=postgresql://user:password@localhost:5432/campusfeeds
API_HOST=0.0.0.0
API_PORT=8000
API_DEBUG=True
```

### project.json
包含项目元数据、技术栈和快速启动命令

---

## 📝 Mock AI 解析规则

### 食品级别检测
- **Full Meal**: Pizza, Sandwiches, Tacos, Pasta, Lunch, Dinner
- **Light Snack**: Cookies, Bagels, Donuts, Muffins
- **Beverage Only**: Coffee, Tea, Juice, Soda

### 标签分类
- **饮食**: Vegetarian, Vegan, Gluten-Free, Nut-Free
- **访问权限**: Public Open, PhD Students Only, Faculty & Staff Only
- **事件类型**: Academic Event, Student Organization, Competition

---

## 🐛 常见问题

**Q: 前端无法连接到后端？**
- 确保后端运行在 http://localhost:8000
- 检查防火墙设置
- 在 `lib/services/api_service.dart` 中验证 baseUrl

**Q: 数据库连接失败？**
- 确保 PostgreSQL 已启动
- 验证数据库名称：`campusfeeds`
- 检查连接字符串和凭据

**Q: Flutter 包获取失败？**
- 运行 `flutter clean`
- 再次运行 `flutter pub get`
- 检查网络连接

---

## 📚 下一步

1. **集成真实 LLM API**（OpenAI、Anthropic 等）
2. **添加用户认证**
3. **实现位置服务和地图**
4. **添加事件通知**
5. **构建管理员面板**

---

## ✨ Pencil MCP 集成

你的 VS Code 已配置好 Pencil MCP。这将使你能够：
- 使用 AI 辅助编程
- 快速生成代码片段
- 获取代码建议和优化


---

祝你使用 CampusFeeds！🎉🍕
