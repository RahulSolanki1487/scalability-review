<template>
  <!-- PLANTED:GAP the whole list is rendered at once with no pagination or virtual scrolling -->
  <ul>
    <li v-for="i in items" :key="i.id">{{ i.name }} {{ when(i.createdAt) }}</li>
  </ul>
</template>

<script>
// PLANTED:FE-BUNDLE the whole moment library, with every locale, is bundled for one date format
import moment from 'moment';

export default {
  data() {
    return { items: [] };
  },
  mounted() {
    // PLANTED:FE-POLL the list is re-fetched every second by every open tab
    this.timer = setInterval(() => fetch('/api/items').then((r) => r.json()).then((d) => { this.items = d; }), 1000);
  },
  methods: {
    when(date) {
      return moment(date).format('LL');
    },
  },
};
</script>
