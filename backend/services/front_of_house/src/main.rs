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
use tokio::sync::Mutex;
use std::{sync::Arc, vec};


#[tokio::main]
async fn main(){
    let counter = Arc::new(Mutex::new(0));

    let mut handles = Vec::new();

    for _ in 0..5{
        let counter2 = Arc::clone(&counter);

        let handle = tokio::spawn(async move {
            for i in 0..1000{
            // since we're using tokio's mutex, we use await instead of unwrap here
            let mut data = counter2.lock().await;
            // now we have to dereference the mutex guard and do some magic
            *data+=1
        }});
        handles.push(handle)
    }
    for handle in handles {
        handle.await.unwrap();
    }

    let final_count = counter.lock().await;

    println!("Final count: {}", *final_count);

}