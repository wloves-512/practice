<template>
  <div class="campus-schedule-shell">
    <header class="shell-header">
      <h1 class="title">校园课表</h1>
      <nav class="subtabs" aria-label="校园课表子页面">
        <router-link
          to="/campus-schedule/import"
          class="subtab"
          active-class="active"
        >
          课表导入
        </router-link>
        <router-link
          to="/campus-schedule/view"
          class="subtab"
          active-class="active"
        >
          课表查看
        </router-link>
      </nav>
    </header>
    <div class="shell-body">
      <router-view />
    </div>
  </div>
</template>

<style scoped>
.campus-schedule-shell {
  max-width: 1100px;
  margin: 0 auto;
}

.shell-header {
  margin-bottom: 20px;
}

.title {
  margin: 0 0 12px;
  font-size: 22px;
  font-weight: 700;
  color: #0f172a;
}

.subtabs {
  display: inline-flex;
  gap: 8px;
  padding: 4px;
  background: #f1f5f9;
  border-radius: 10px;
}

.subtab {
  padding: 10px 20px;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 500;
  color: #64748b;
  text-decoration: none;
  transition: background 0.2s, color 0.2s;
}

.subtab:hover {
  color: #0f172a;
  background: rgba(255, 255, 255, 0.7);
}

.subtab.active {
  background: #fff;
  color: #0f766e;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.08);
}

.shell-body {
  min-height: 200px;
}
</style>
