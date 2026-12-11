# 异人之下 · 云资讯监控（手机推送）

电脑关机也能收提醒：GitHub Actions 每 5 分钟查一次官网资讯接口，
发现新内容推一条通知到手机（ntfy App）。

**全程免费**：不用认证、不用实名、不绑手机号、App 无内购。

监控源：`https://yirenzhixia.qq.com/web202409/news.html` 背后的接口，
覆盖「最新 / 新闻 / 公告 / 活动 / 视频」五个栏目。

---

## 一次性配置（约 5 分钟）

### 1. 装 ntfy 并订阅主题

1. 安卓应用商店搜 **ntfy**（或去 <https://ntfy.sh> 下 APK / F-Droid 搜 ntfy）
2. 打开 App → 右上角 **+**（Subscribe to topic）
3. 主题名填一个**别人猜不到**的，例如：

   ```
   yrzx-a7f3k9q2x
   ```

   > 公开服务器上，谁知道主题名谁就能订阅，所以别用 `test`、`yrzx` 这种。
   > 自己记住这个名字，后面要填到 GitHub 里。

4. 订阅后在 App 里能手动发一条测试消息给自己（可选）

### 2. 建仓库

1. 登录 <https://github.com>，右上角 **+** → **New repository**
2. 名字随意，例如 `yrzx-watch`
3. 可见性选 **Public**
   > 必须 Public：私有仓库 Actions 每月只有 2000 分钟免费额度，
   > 5 分钟一次会超额。公开仓库免费不限量。
4. 勾选 **Add a README file**，创建

### 3. 上传文件

把这个文件夹里的内容传上去（网页端 **Add file → Upload files**）：

```
watch.py
state.json
.github/workflows/watch.yml
```

> `.github/workflows/watch.yml` 路径不能变，否则不会触发。

### 4. 填 Secret

仓库页面 → **Settings** → 左侧 **Secrets and variables** → **Actions**
→ **New repository secret**：

| Name | 值 |
|---|---|
| `NTFY_TOPIC` | 第 1 步订阅的主题名，如 `yrzx-a7f3k9q2x` |

> 如果 ntfy.sh 在你那边访问慢，可以在 **Variables** 里加
> `NTFY_SERVER` 指向别的公共实例或自建服务器。

### 5. 开启并测试

1. 仓库顶部 **Actions** 标签 → 若提示启用，点 **I understand my workflows, go ahead and enable them**
2. 左侧选 `yrzx-watch` → 右侧 **Run workflow** → 绿色 **Run workflow**
3. 等十几秒看日志：
   - `new 0` 表示还没新内容，正常，不会推送
   - 想立刻验证通道，把 `state.json` 里的 `seen` 改成 `[]` 再跑一次，
     手机马上会收到推送（跑完脚本会自动写回真实记录）

完成。之后每 5 分钟自动跑，有新资讯手机就响。

---

## 说明

- **通知内容**：标题 + 发布时间 + 链接，点通知直接打开资讯页。
- **延迟**：GitHub 定时任务高峰期会排队，实际可能慢 5～15 分钟。
- **去重**：`state.json` 里的 `seen` 记录已推过的 ID，同一条只推一次。
- **60 天无活动会被停**：GitHub 会停用长期无提交仓库的定时任务；
  这里每次运行都会提交 `state.json`，所以不会触发。
- **本地测试**：`python watch.py --dry-run` 只打印不推送。
- **备用渠道**：脚本还内置了邮箱（`MAIL_USER`/`MAIL_PASS`）和
  PushPlus（`PUSHPLUS_TOKEN`），配了对应环境变量就会自动回退使用。
