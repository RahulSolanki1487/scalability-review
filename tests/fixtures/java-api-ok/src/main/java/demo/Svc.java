package demo;

@Transactional(readOnly = true)
public class Svc {
    public Page<Object> all(Repo repo, Pageable pageable) {
        log.debug("Listing items for {}", user);
        try {
            return repo.findAll(pageable);
        } catch (Exception e) {
            log.error("Listing failed", e);
            throw e;
        }
    }
}
