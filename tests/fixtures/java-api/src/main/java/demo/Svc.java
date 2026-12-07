package demo;

@Transactional
public class Svc {
    @Scheduled(fixedRate = 1000)
    public void tick() {}

    @OneToMany(fetch = FetchType.EAGER)
    private java.util.List<Object> children;

    public java.util.List<Object> all(Repo repo) {
        log.info("Listing items for " + user);
        try {
            return repo.findAll();
        } catch (Exception e) {
            log.error(e.getMessage());
            throw e;
        }
    }
}
