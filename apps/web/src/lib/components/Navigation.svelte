<script>
    let {
        class: className = "",
        backPages = [],
        forwardPages = [],
    } = $props();
</script>

<div class="flex {className}">
    <a href="#" aria-label="Back" class="flex h-1 w-[32px] shrink-0 items-center justify-center {backPages.length > 0 ? 'text-content' : 'text-muted'}">
        <span class="material-symbols-outlined text-[28px]" aria-hidden="true">arrow_back_ios_new</span>
    </a>

    <a href="#" aria-label="Forward" class="flex h-1 w-[32px] shrink-0 items-center justify-center {forwardPages.length > 0 ? 'text-content' : 'text-muted'}">
        <span class="material-symbols-outlined text-[28px]" aria-hidden="true">arrow_forward_ios</span>
    </a>
</div>