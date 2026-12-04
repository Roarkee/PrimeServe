// use axum::{Router, routing::get};
// use tokio::net::TcpListener;

// async fn health() -> &'static str {"ok"}
 
// #[tokio::main]
// async fn main() -> Result<(), Box<dyn std::error::Error>> {

//     let app = Router::new().route("/health", get(health));

//     let listener = TcpListener::bind("0.0.0.0:8000").await?;

//     axum::serve(listener, app).await?;

//     Ok(())

// }
use tokio::time::{sleep, Duration};
use tower::{Layer, Service};

async fn prepare(name:&str, time:u64){
    println!("{name} started order");
    sleep(Duration::from_secs(time)).await;
    println!("{name} has finished order")
}


pub struct LoggingLayer;


pub struct LoggingService<S> {
    inner : S,
}

impl<S> Layer<S> for LoggingLayer{
    type Service = LoggingService<S>;

    fn layer(&self, inner: S) ->Self::Service{
        LoggingService{inner}
    }
}

impl<S, Request> Service<Request> for LoggingService<S> where S:Service<Request>{

        type Response = S::Response;
        type Error = S::Error;
        type Future = S::Future;
    
        fn poll_ready(&mut self, cx: &mut std::task::Context<'_>) -> std::task::Poll<Result<(), Self::Error>> {
            self.inner.poll_ready(cx)
        }

        fn call(&mut self, req: Request) ->Self::Future {
            // so with this block there's going to be a lifetime problem
            // you cannot call await directly to future because first this is a sync function
            // so that would not even compile and second if you changed the funciton to an async one, it wouldn't
            // match tower's definition
            let future = self.inner.call(req);

   
        }
}

#[tokio::main]
async fn main(){

    let ama = tokio::spawn(async move{prepare("ama", 3).await});
    let kofi = tokio::spawn(async move{prepare("kofi", 1).await});
    let boss = tokio::spawn(async move{prepare("boss", 2).await});
    
    ama.await.unwrap();
    kofi.await.unwrap();
    boss.await.unwrap();
}