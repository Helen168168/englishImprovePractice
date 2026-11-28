<script setup lang="ts">
import { Headset, Calendar, Plus } from '@element-plus/icons-vue'
</script>

<template>
  <div class="shell">
    <aside class="sidebar">
      <div class="brand"><span class="logo"><Headset /></span><div><b>EchoStep</b><small>每日英语成长</small></div></div>
      <nav>
        <RouterLink to="/practice/new"><Plus />今日训练</RouterLink>
        <RouterLink to="/review"><Calendar />复习中心</RouterLink>
      </nav>
      <div class="motto">每天练一点<br>让进步有迹可循</div>
    </aside>
    <main><RouterView /></main>
  </div>
</template>
