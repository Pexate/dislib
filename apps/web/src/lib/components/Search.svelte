<script>
    let {
        placeholder = "Search...",
        height = "h-1",
        sides = "border",
        class: className = "",
    } = $props();
</script>

<input
    type="search"
    {placeholder}
    class="{height} w-full max-w-xl appearance-none rounded-none {sides} border-border bg-page px-0.25 text-content placeholder:text-muted focus:outline-none focus:ring-0 focus:shadow-none  {className}"
/>